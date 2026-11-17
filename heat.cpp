#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

struct Options {
    std::string test_case = "1";
    std::string decomp = "serial";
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
    if (o.decomp != "serial") throw std::runtime_error("Part 1 supports --decomp serial only");
    if (!std::isfinite(o.r) || o.r <= 0 || o.r > 0.25)
        throw std::runtime_error("Unstable r: require 0 < r <= 0.25");
    if (o.use_T && o.use_steps) throw std::runtime_error("Choose --T or --steps, not both");
    if (o.use_T && (!std::isfinite(o.T) || o.T <= 0))
        throw std::runtime_error("--T must be positive and finite");
    if (!o.use_T && o.steps <= 0) throw std::runtime_error("--steps must be positive");
    return o;
}

int main(int argc, char** argv) {
    try {
        const Options opt = parse_args(argc, argv);
        const int N = opt.N;
        const int width = N + 1;
        const double h = 1.0 / N;
        const double alpha = 1.0;
        long long steps = opt.steps;
        double dt = opt.r * h * h / alpha;
        if (opt.use_T) {
            // An integer number of steps must land exactly at the requested T.
            steps = static_cast<long long>(std::ceil(opt.T / dt));
            if (steps < 1) steps = 1;
            dt = opt.T / static_cast<double>(steps);
        }
        const double r = alpha * dt / (h * h);
        if (r > 0.25) throw std::runtime_error("Computed r is unstable");
        const double final_time = opt.use_T ? opt.T : steps * dt;

        // Contiguous, row-major grid: j is the row, i is the column.
        auto index = [width](int i, int j) -> std::size_t {
            return static_cast<std::size_t>(j) * width + i;
        };
        const std::size_t count = static_cast<std::size_t>(width) * width;
        std::vector<double> u_old(count, 0.0), u_new(count, 0.0);
        const double pi = std::acos(-1.0);

        if (opt.test_case == "V") {
            for (int j = 1; j < N; ++j)
                for (int i = 1; i < N; ++i)
                    u_old[index(i, j)] = std::sin(pi * i * h) * std::sin(pi * j * h);
            // All four boundaries remain zero in both arrays.
        } else {
            for (int j = 0; j <= N; ++j) {
                for (int i = 0; i <= N; ++i) {
                    const bool hot = (opt.test_case == "1")
                        ? (i == 0 || i == N || j == 0 || j == N)
                        : (j == 0 || j == N);  // Corners are hot in Case 2.
                    if (i == 0 || i == N || j == 0 || j == N) {
                        u_old[index(i, j)] = hot ? 1.0 : 0.0;
                        u_new[index(i, j)] = hot ? 1.0 : 0.0;
                    }
                }
            }
        }

        const auto start = std::chrono::steady_clock::now();
        for (long long step = 0; step < steps; ++step) {
            for (int j = 1; j < N; ++j) {
                for (int i = 1; i < N; ++i) {
                    const std::size_t center = index(i, j);
                    const double neighbors = u_old[index(i-1,j)] + u_old[index(i+1,j)]
                                           + u_old[index(i,j-1)] + u_old[index(i,j+1)];
                    u_new[center] = (1.0 - 4.0*r) * u_old[center] + r * neighbors;
                }
            }
            u_old.swap(u_new);  // No full-grid copy.
        }
        const auto stop = std::chrono::steady_clock::now();
        const double seconds = std::chrono::duration<double>(stop - start).count();

        double err_inf = 0.0, err_l2h = 0.0;
        if (opt.test_case == "V") {
            double sum_sq = 0.0;
            const double decay = std::exp(-2.0 * pi * pi * final_time);
            for (int j = 0; j <= N; ++j)
                for (int i = 0; i <= N; ++i) {
                    const double exact = std::sin(pi * i * h) * std::sin(pi * j * h) * decay;
                    const double error = std::abs(u_old[index(i,j)] - exact);
                    err_inf = std::max(err_inf, error);
                    sum_sq += error * error;
                }
            err_l2h = h * std::sqrt(sum_sq);
        }

        if (!opt.output.empty()) {
            // Ubuntu x86-64 uses little-endian IEEE-754 doubles.
            std::ofstream out(opt.output, std::ios::binary);
            if (!out) throw std::runtime_error("Cannot open output file: " + opt.output);
            out.write(reinterpret_cast<const char*>(u_old.data()),
                      static_cast<std::streamsize>(u_old.size() * sizeof(double)));
            if (!out) throw std::runtime_error("Failed writing output file");
        }

        std::cout << std::setprecision(12) << "decomp=serial"
                  << " case=" << opt.test_case
                  << " P=1 N=" << N
                  << " steps=" << steps
                  << " r=" << r
                  << " T=" << final_time
                  << " t_total=" << seconds
                  << " t_comp=" << seconds
                  << " t_comm=0";
        if (opt.test_case == "V")
            std::cout << " err_inf=" << err_inf << " err_l2h=" << err_l2h;
        std::cout << '\n';
    } catch (const std::exception& ex) {
        std::cerr << "Error: " << ex.what() << '\n';
        return 1;
    }
}

