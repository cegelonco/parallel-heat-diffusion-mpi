// MPI 2D block heat solver (Part 3).
// The independent serial reference is heat.cpp; the 1D version is heat_strips.cpp.
// Compile with mpic++ (C++17, -O2, -ffp-contract=off, -DOMPI_SKIP_MPICXX).
#include <mpi.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

struct Options {
    std::string test_case = "1";
    std::string decomp = "blocks";
    std::string output;
    int N = 32;
    double r = 0.2;
    double T = 0.0;
    long long steps = 100;
    bool use_T = false;
    bool use_steps = false;
};

Options parse_args(int argc, char** argv) {
    Options o;
    for (int k = 1; k < argc; ++k) {
        const std::string flag = argv[k];
        if (k + 1 >= argc) throw std::runtime_error("Missing value for " + flag);
        const std::string value = argv[++k];
        if (flag == "--case") o.test_case = value;
        else if (flag == "--decomp") o.decomp = value;
        else if (flag == "--N") o.N = std::stoi(value);
        else if (flag == "--r") o.r = std::stod(value);
        else if (flag == "--T") { o.T = std::stod(value); o.use_T = true; }
        else if (flag == "--steps") { o.steps = std::stoll(value); o.use_steps = true; }
        else if (flag == "--out") o.output = value;
        else throw std::runtime_error("Unknown option: " + flag);
    }
    if (o.N < 2) throw std::runtime_error("N must be at least 2");
    if (o.test_case != "1" && o.test_case != "2" && o.test_case != "V")
        throw std::runtime_error("--case must be 1, 2 or V");
    if (o.decomp != "blocks")
        throw std::runtime_error("This executable supports --decomp blocks only");
    if (!std::isfinite(o.r) || o.r <= 0.0 || o.r > 0.25)
        throw std::runtime_error("Unstable r: require 0 < r <= 0.25");
    if (o.use_T && o.use_steps)
        throw std::runtime_error("Choose --T or --steps, not both");
    if (o.use_T && (!std::isfinite(o.T) || o.T <= 0.0))
        throw std::runtime_error("--T must be positive and finite");
    if (!o.use_T && o.steps <= 0)
        throw std::runtime_error("--steps must be positive");
    return o;
}

// Evenly distribute the N-1 interior nodes, giving any remainder to low coordinates.
int block_length(int interior, int partitions, int coord) {
    return interior / partitions + (coord < interior % partitions ? 1 : 0);
}
int block_start(int interior, int partitions, int coord) {
    return 1 + coord * (interior / partitions) + std::min(coord, interior % partitions);
}

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);
    int world_rank = 0, P = 1;
    MPI_Comm_rank(MPI_COMM_WORLD, &world_rank);
    MPI_Comm_size(MPI_COMM_WORLD, &P);
    MPI_Comm cart = MPI_COMM_NULL;
    MPI_Datatype column_type = MPI_DATATYPE_NULL;
    try {
        const Options opt = parse_args(argc, argv);
        const int N = opt.N;
        const int interior = N - 1;
        const int width = N + 1;
        const double h = 1.0 / N;
        const double alpha = 1.0;
        const double pi = std::acos(-1.0);
        long long steps = opt.steps;
        double dt = opt.r * h * h / alpha;
        if (opt.use_T) {
            steps = static_cast<long long>(std::ceil(opt.T / dt));
            if (steps < 1) steps = 1;
            dt = opt.T / static_cast<double>(steps);
        }
        const double r = alpha * dt / (h * h);
        if (r > 0.25) throw std::runtime_error("Computed r is unstable");
        const double final_time = opt.use_T ? opt.T : steps * dt;

        // dims[0] partitions rows (y), dims[1] partitions columns (x).
        int dims[2] = {0, 0};
        MPI_Dims_create(P, 2, dims);
        if (dims[0] > interior || dims[1] > interior)
            throw std::runtime_error("Process grid too large: each block needs an interior node");
        int periods[2] = {0, 0}; // Non-periodic Dirichlet boundaries.
        MPI_Cart_create(MPI_COMM_WORLD, 2, dims, periods, 0, &cart);
        if (cart == MPI_COMM_NULL) throw std::runtime_error("Cannot create MPI Cartesian grid");
        int rank = 0;
        MPI_Comm_rank(cart, &rank);
        int coords[2] = {0, 0};
        MPI_Cart_coords(cart, rank, 2, coords);

        const int ny = block_length(interior, dims[0], coords[0]);
        const int nx = block_length(interior, dims[1], coords[1]);
        const int first_y = block_start(interior, dims[0], coords[0]);
        const int first_x = block_start(interior, dims[1], coords[1]);
        const int pitch = nx + 2;

        // Rows grow in the +y direction, columns in the +x direction.
        int south, north, west, east;
        MPI_Cart_shift(cart, 0, 1, &south, &north);
        MPI_Cart_shift(cart, 1, 1, &west, &east);
        auto index = [pitch](int i, int j) -> std::size_t {
            return static_cast<std::size_t>(j) * pitch + i;
        };
        const std::size_t local_count = static_cast<std::size_t>(ny + 2) * pitch;
        std::vector<double> u_old(local_count, 0.0), u_new(local_count, 0.0);

        // Physical edge values are fixed in BOTH arrays across swaps.
        // In Case 2, horizontal edges (including corners) are hot; vertical edges cold.
        const double vertical_hot = (opt.test_case == "1") ? 1.0 : 0.0;
        const double horizontal_hot = (opt.test_case == "V") ? 0.0 : 1.0;
        if (west == MPI_PROC_NULL) {
            for (int j = 0; j <= ny + 1; ++j) {
                u_old[index(0, j)] = vertical_hot;
                u_new[index(0, j)] = vertical_hot;
            }
        }
        if (east == MPI_PROC_NULL) {
            for (int j = 0; j <= ny + 1; ++j) {
                u_old[index(nx + 1, j)] = vertical_hot;
                u_new[index(nx + 1, j)] = vertical_hot;
            }
        }
        if (south == MPI_PROC_NULL) {
            for (int i = 0; i <= nx + 1; ++i) {
                u_old[index(i, 0)] = horizontal_hot;
                u_new[index(i, 0)] = horizontal_hot;
            }
        }
        if (north == MPI_PROC_NULL) {
            for (int i = 0; i <= nx + 1; ++i) {
                u_old[index(i, ny + 1)] = horizontal_hot;
                u_new[index(i, ny + 1)] = horizontal_hot;
            }
        }
        if (opt.test_case == "V") {
            for (int j = 1; j <= ny; ++j) {
                const int global_j = first_y + j - 1;
                for (int i = 1; i <= nx; ++i) {
                    const int global_i = first_x + i - 1;
                    u_old[index(i,j)] = std::sin(pi * global_i * h) * std::sin(pi * global_j * h);
                }
            }
        }

        // Columns are strided in row-major memory. MPI_Type_vector avoids packing by hand.
        MPI_Type_vector(ny, 1, pitch, MPI_DOUBLE, &column_type);
        MPI_Type_commit(&column_type);

        double t_comp = 0.0, t_comm = 0.0;
        MPI_Barrier(cart);
        const double time_start = MPI_Wtime();
        for (long long step = 0; step < steps; ++step) {
            const double communication_start = MPI_Wtime();
            // Send +y boundary, receive ghost at -y (and vice versa).
            MPI_Sendrecv(u_old.data() + index(1, ny), nx, MPI_DOUBLE, north, 11,
                         u_old.data() + index(1, 0), nx, MPI_DOUBLE, south, 11,
                         cart, MPI_STATUS_IGNORE);
            MPI_Sendrecv(u_old.data() + index(1, 1), nx, MPI_DOUBLE, south, 12,
                         u_old.data() + index(1, ny + 1), nx, MPI_DOUBLE, north, 12,
                         cart, MPI_STATUS_IGNORE);
            // Send +x owned column, receive ghost at -x (and vice versa).
            MPI_Sendrecv(u_old.data() + index(nx, 1), 1, column_type, east, 21,
                         u_old.data() + index(0, 1), 1, column_type, west, 21,
                         cart, MPI_STATUS_IGNORE);
            MPI_Sendrecv(u_old.data() + index(1, 1), 1, column_type, west, 22,
                         u_old.data() + index(nx + 1, 1), 1, column_type, east, 22,
                         cart, MPI_STATUS_IGNORE);
            t_comm += MPI_Wtime() - communication_start;

            const double computation_start = MPI_Wtime();
            for (int j = 1; j <= ny; ++j) {
                for (int i = 1; i <= nx; ++i) {
                    const std::size_t center = index(i,j);
                    // Keep arithmetic order identical to heat.cpp for bytewise comparison.
                    const double neighbors = u_old[index(i-1,j)] + u_old[index(i+1,j)]
                                           + u_old[index(i,j-1)] + u_old[index(i,j+1)];
                    u_new[center] = (1.0 - 4.0*r) * u_old[center] + r * neighbors;
                }
            }
            u_old.swap(u_new);
            t_comp += MPI_Wtime() - computation_start;
        }
        const double local_total = MPI_Wtime() - time_start;

        double max_comp = 0, max_comm = 0, max_total = 0;
        MPI_Reduce(&t_comp, &max_comp, 1, MPI_DOUBLE, MPI_MAX, 0, cart);
        MPI_Reduce(&t_comm, &max_comm, 1, MPI_DOUBLE, MPI_MAX, 0, cart);
        MPI_Reduce(&local_total, &max_total, 1, MPI_DOUBLE, MPI_MAX, 0, cart);

        // Pack interior block rows before MPI_Gatherv: ranks have different widths.
        std::vector<double> packed(static_cast<std::size_t>(nx) * ny);
        for (int j = 1; j <= ny; ++j)
            std::copy_n(u_old.data() + index(1,j), nx,
                        packed.data() + static_cast<std::size_t>(j-1) * nx);

        std::vector<int> counts, offsets;
        std::vector<double> gathered;
        if (rank == 0) {
            counts.resize(P);
            offsets.resize(P);
            int position = 0;
            for (int p = 0; p < P; ++p) {
                int c[2];
                MPI_Cart_coords(cart, p, 2, c);
                counts[p] = block_length(interior, dims[0], c[0]) *
                            block_length(interior, dims[1], c[1]);
                offsets[p] = position;
                position += counts[p];
            }
            gathered.resize(static_cast<std::size_t>(position));
        }
        MPI_Gatherv(packed.data(), nx*ny, MPI_DOUBLE,
                    rank == 0 ? gathered.data() : nullptr,
                    rank == 0 ? counts.data() : nullptr,
                    rank == 0 ? offsets.data() : nullptr,
                    MPI_DOUBLE, 0, cart);

        if (rank == 0) {
            std::vector<double> full(static_cast<std::size_t>(width)*width, 0.0);
            if (opt.test_case != "V") {
                for (int j = 0; j <= N; ++j) {
                    const double side = opt.test_case == "1" ? 1.0 : 0.0;
                    full[static_cast<std::size_t>(j) * width] = side;
                    full[static_cast<std::size_t>(j) * width + N] = side;
                }
                for (int i = 0; i <= N; ++i) {
                    full[i] = 1.0;
                    full[static_cast<std::size_t>(N) * width + i] = 1.0;
                }
            }
            for (int p = 0; p < P; ++p) {
                int c[2];
                MPI_Cart_coords(cart, p, 2, c);
                const int block_ny = block_length(interior, dims[0], c[0]);
                const int block_nx = block_length(interior, dims[1], c[1]);
                const int y0 = block_start(interior, dims[0], c[0]);
                const int x0 = block_start(interior, dims[1], c[1]);
                for (int j = 0; j < block_ny; ++j) {
                    const std::size_t from = static_cast<std::size_t>(offsets[p]) +
                                             static_cast<std::size_t>(j) * block_nx;
                    const std::size_t to = static_cast<std::size_t>(y0+j) * width + x0;
                    std::copy_n(gathered.data()+from, block_nx, full.data()+to);
                }
            }
            double err_inf = 0, err_l2h = 0;
            if (opt.test_case == "V") {
                double sum_sq = 0;
                const double decay = std::exp(-2.0 * pi * pi * final_time);
                for (int j = 0; j <= N; ++j) {
                    for (int i = 0; i <= N; ++i) {
                        const double exact = std::sin(pi*i*h) * std::sin(pi*j*h) * decay;
                        const double error = std::abs(full[static_cast<std::size_t>(j)*width+i] - exact);
                        err_inf = std::max(err_inf, error);
                        sum_sq += error * error;
                    }
                }
                err_l2h = h * std::sqrt(sum_sq);
            }
            if (!opt.output.empty()) {
                std::ofstream out(opt.output, std::ios::binary);
                if (!out) throw std::runtime_error("Cannot open output file: " + opt.output);
                out.write(reinterpret_cast<const char*>(full.data()),
                          static_cast<std::streamsize>(full.size()*sizeof(double)));
                if (!out) throw std::runtime_error("Failed writing output file");
            }
            std::cout << std::setprecision(12) << "decomp=blocks"
                      << " case=" << opt.test_case
                      << " P=" << P << " N=" << N
                      << " Px=" << dims[1] << " Py=" << dims[0]
                      << " steps=" << steps
                      << " r=" << r << " T=" << final_time
                      << " t_total=" << max_total
                      << " t_comp=" << max_comp
                      << " t_comm=" << max_comm;
            if (opt.test_case == "V")
                std::cout << " err_inf=" << err_inf << " err_l2h=" << err_l2h;
            std::cout << '\n';
        }
        MPI_Type_free(&column_type);
        MPI_Comm_free(&cart);
    } catch (const std::exception& ex) {
        std::cerr << "rank " << world_rank << ": Error: " << ex.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
    MPI_Finalize();
    return 0;
}
