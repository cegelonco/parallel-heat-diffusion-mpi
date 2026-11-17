
#include <mpi.h>
#include <iostream>
#include <vector>
#include <cstdlib>

int main(int argc, char** argv) {
    MPI_Init(&argc, &argv);

    int rank, size;
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);
    MPI_Comm_size(MPI_COMM_WORLD, &size);

    if (size != 2) {
        if (rank == 0)
            std::cerr << "Run with exactly 2 processes\n";
        MPI_Finalize();
        return 1;
    }

    // Message size and number of repetitions
    int bytes = (argc > 1) ? std::atoi(argv[1]) : 8;
    int repeats = (argc > 2) ? std::atoi(argv[2]) : 100;

    if (bytes < 1 || bytes > 16 * 1024 * 1024 || repeats < 1) {
        if (rank == 0)
            std::cerr << "Invalid size or repetitions\n";
        MPI_Finalize();
        return 1;
    }

    std::vector<char> buffer(bytes, 'A');

    MPI_Barrier(MPI_COMM_WORLD);

    double start = MPI_Wtime();

    for (int i = 0; i < repeats; i++) {
        if (rank == 0) {
            MPI_Send(buffer.data(), bytes, MPI_BYTE,
                     1, 0, MPI_COMM_WORLD);
            MPI_Recv(buffer.data(), bytes, MPI_BYTE,
                     1, 1, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        } else {
            MPI_Recv(buffer.data(), bytes, MPI_BYTE,
                     0, 0, MPI_COMM_WORLD, MPI_STATUS_IGNORE);
            MPI_Send(buffer.data(), bytes, MPI_BYTE,
                     0, 1, MPI_COMM_WORLD);
        }
    }

    double end = MPI_Wtime();

    if (rank == 0) {
        double roundtrip = (end - start) / repeats;
        double oneway = roundtrip / 2.0;

        std::cout << "Message size: " << bytes << " bytes\n";
        std::cout << "Round-trip time: "
                  << roundtrip * 1000 << " ms\n";
        std::cout << "One-way time: "
                  << oneway * 1000 << " ms\n";
    }

    MPI_Finalize();
    return 0;
}

