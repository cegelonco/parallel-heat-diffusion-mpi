CXX = g++
CXXFLAGS = -std=c++17 -O2 -ffp-contract=off -Wall -Wextra

all: heat

heat: heat.cpp
	$(CXX) $(CXXFLAGS) heat.cpp -o heat

clean:
	rm -f heat

.PHONY: all clean
