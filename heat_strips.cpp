// MPI 1D strip heat solver.  Keep heat.cpp as the independent serial reference.
// Compile: mpic++ -std=c++17 -O2 -ffp-contract=off -Wall -Wextra heat_strips.cpp -o heat_strips
#include <mpi.h>

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>

struct Options {
    std::string test_case = "1";
    std::string decomp = "strips";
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
        else if (flag == "--T") {
            o.T = std::stod(value);
            o.use_T = true;
        } else if (flag == "--steps") {
            o.steps = std::stoll(value);
            o.use_steps = true;
        } else if (flag == "--out") o.output = value;
        else throw std::runtime_error("Unknown option: " + flag);
    }
    if (o.N < 2) throw std::runtime_error("N must be at least 2");
    if (o.test_case != "1" && o.test_case != "2" && o.test_case != "V")
        throw std::runtime_error("--case must be 1, 2 or V");
    if (o.decomp != "strips")
        throw std::runtime_error("This executable supports --decomp strips only; use ./heat for serial");
    if (!std::isfinite(o.r) || o.r <= 0.0 || o.r > 0.25)
        throw std::runtime_error("Unstable r: require 0 < r <= 0.25");
    if (o.use_T && o.use_steps) throw std::runtime_error("Choose --T or --steps, not both");
    if (o.use_T && (!std::isfinite(o.T) || o.T <= 0.0))
        throw std::runtime_error("--T must be positive and finite");
    if (!o.use_T && o.steps <= 0) throw std::runtime_error("--steps must be positive");
    return o;
}

// First 'extra' ranks own one more interior row.
int local_rows(int N, int P, int rank) {
    const int interior = N - 1;
    return interior / P + (rank < interior % P ? 1 : 0);
}
int first_row(int N, int P, int rank) {
    const int interior = N - 1;
    return 1 + rank * (interior / P) + std::min(rank, interior % P);
}

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);
    int rank = 0, P = 1;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &P);
    try {
        const Options opt = parse_args(argc, argv);
        const int N = opt.N;
        if (P > N - 1) throw std::runtime_error("Need P <= N-1 so each rank owns an interior row");
        const int width = N + 1;
        const int owned = local_rows(N, P, rank);
        const int first = first_row(N, P, rank);
        const double h = 1.0 / N;
        const double alpha = 1.0;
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
        const double pi = std::acos(-1.0);

        // Local rows 1...owned are physical interior rows. 0 and owned+1 are ghosts.
        auto index = [width](int i, int j_local) -> std::size_t {
            return static_cast<std::size_t>(j_local) * width + i;
        };
        const std::size_t local_count = static_cast<std::size_t>(owned + 2) * width;
        std::vector<double> u_old(local_count, 0.0);
        std::vector<double> u_new(local_count, 0.0);

        // The two physical boundary rows live in the end ranks' ghost storage.
        if (rank == 0 && opt.test_case != "V") {
            for (int i = 0; i <= N; ++i) {
                u_old[index(i, 0)] = 1.0;
                u_new[index(i, 0)] = 1.0;
            }
        }
        if (rank == P - 1 && opt.test_case != "V") {
            for (int i = 0; i <= N; ++i) {
                u_old[index(i, owned + 1)] = 1.0;
                u_new[index(i, owned + 1)] = 1.0;
            }
        }

        for (int j = 1; j <= owned; ++j) {
            const int global_j = first + j - 1;
            for (int i = 0; i <= N; ++i) {
                if (opt.test_case == "V") {
                    if (i > 0 && i < N) {
                        u_old[index(i,j)] = std::sin(pi * i * h) * std::sin(pi * global_j * h);
                    }
                } else if (opt.test_case == "1" && (i == 0 || i == N)) {
                    u_old[index(i,j)] = 1.0;
                    u_new[index(i,j)] = 1.0;
                }
                // Case 2: left/right edges stay 0, top/bottom are 1.
            }
        }

        const int below = (rank == 0) ? MPI_PROC_NULL : rank - 1;
        const int above = (rank == P - 1) ? MPI_PROC_NULL : rank + 1;
        double t_comp = 0.0, t_comm = 0.0;
        MPI_Barrier(MPI_COMM_WORLD);
        const double time_start = MPI_Wtime();
        for (long long step = 0; step < steps; ++step) {
            const double comm_start = MPI_Wtime();

            // Send top owned row UP and receive bottom ghost FROM BELOW, tag 11.
            MPI_Sendrecv(u_old.data() + index(0, owned), width, MPI_DOUBLE, above, 11,
                         u_old.data() + index(0, 0), width, MPI_DOUBLE, below, 11,
                         MPI_COMM_WORLD, MPI_STATUS_IGNORE);
            // Send bottom owned row DOWN and receive top ghost FROM ABOVE, tag 12.
            MPI_Sendrecv(u_old.data() + index(0, 1), width, MPI_DOUBLE, below, 12,
                         u_old.data() + index(0, owned + 1), width, MPI_DOUBLE, above, 12,
                         MPI_COMM_WORLD, MPI_STATUS_IGNORE);
            t_comm += MPI_Wtime() - comm_start;

            const double comp_start = MPI_Wtime();
            for (int j = 1; j <= owned; ++j) {
                for (int i = 1; i < N; ++i) {
                    const std::size_t center = index(i, j);
                    // Preserve the EXACT operation order of the serial heat.cpp.
                    const double neighbors = u_old[index(i-1,j)] + u_old[index(i+1,j)]
                                           + u_old[index(i,j-1)] + u_old[index(i,j+1)];
                    u_new[center] = (1.0 - 4.0*r) * u_old[center] + r * neighbors;
                }
            }
            u_old.swap(u_new);
            t_comp += MPI_Wtime() - comp_start;
        }
        const double local_total = MPI_Wtime() - time_start;

        double max_comp = 0.0, max_comm = 0.0, max_total = 0.0;
        MPI_Reduce(&t_comp, &max_comp, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
        MPI_Reduce(&t_comm, &max_comm, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);
        MPI_Reduce(&local_total, &max_total, 1, MPI_DOUBLE, MPI_MAX, 0, MPI_COMM_WORLD);

        // Gather all owned interior rows into their global positions on rank 0.
        std::vector<int> recvcounts, displs;
        std::vector<double> full;
        if (rank == 0) {
            recvcounts.resize(P);
            displs.resize(P);
            full.assign(static_cast<std::size_t>(width) * width, 0.0);
            for (int p = 0; p < P; ++p) {
                recvcounts[p] = local_rows(N, P, p) * width;
                displs[p] = first_row(N, P, p) * width;
            }
            // Global physical boundary rows; corners are hot in Case 2.
            if (opt.test_case != "V") {
                for (int i = 0; i <= N; ++i) {
                    full[i] = 1.0;
                    full[static_cast<std::size_t>(N) * width + i] = 1.0;
                }
            }
        }
        MPI_Gatherv(u_old.data() + index(0, 1), owned * width, MPI_DOUBLE,
                    rank == 0 ? full.data() : nullptr,
                    rank == 0 ? recvcounts.data() : nullptr,
                    rank == 0 ? displs.data() : nullptr,
                    MPI_DOUBLE, 0, MPI_COMM_WORLD);

        if (rank == 0) {
            double err_inf = 0.0, err_l2h = 0.0;
            if (opt.test_case == "V") {
                double sum_sq = 0.0;
                const double decay = std::exp(-2.0 * pi * pi * final_time);
                for (int j = 0; j <= N; ++j) {
                    for (int i = 0; i <= N; ++i) {
                        const double exact = std::sin(pi * i * h) * std::sin(pi * j * h) * decay;
                        const double error = std::abs(full[static_cast<std::size_t>(j) * width + i] - exact);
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
                          static_cast<std::streamsize>(full.size() * sizeof(double)));
                if (!out) throw std::runtime_error("Failed writing output file");
            }
            std::cout << std::setprecision(12) << "decomp=strips"
                      << " case=" << opt.test_case
                      << " P=" << P << " N=" << N
                      << " steps=" << steps
                      << " r=" << r
                      << " T=" << final_time
                      << " t_total=" << max_total
                      << " t_comp=" << max_comp
                      << " t_comm=" << max_comm;
            if (opt.test_case == "V")
                std::cout << " err_inf=" << err_inf << " err_l2h=" << err_l2h;
            std::cout << '\n';
        }
    } catch (const std::exception& ex) {
        std::cerr << "rank " << rank << ": Error: " << ex.what() << '\n';
        MPI_Abort(MPI_COMM_WORLD, 1);
        return 1;
    }
    MPI_Finalize();
    return 0;
}
