# Pinned toolchain used for the paper: g++ 13.3.0 (Ubuntu 24.04), -O3 -march=native.
CXX      ?= g++
CXXFLAGS ?= -std=c++17 -O3 -march=native -DNDEBUG
INC      := -Iinclude -Iinclude/sip -Ithird_party/pdqsort -Ithird_party/ips4o/include

all: build/bench build/bench_cg build/test_correctness

build/bench: src/bench.cpp include/sip/*.hpp | build
	$(CXX) $(CXXFLAGS) $(INC) $< -o $@

# Valgrind cannot decode AVX-512, so the Cachegrind runs use the same code
# compiled for x86-64-v3 (AVX2).
build/bench_cg: src/bench.cpp include/sip/*.hpp | build
	$(CXX) -std=c++17 -O3 -march=x86-64-v3 -DNDEBUG $(INC) $< -o $@

# tests are built with assertions and sanitizers enabled
build/test_correctness: tests/test_correctness.cpp include/sip/*.hpp | build
	$(CXX) -std=c++17 -O1 -g -fsanitize=address,undefined $(INC) $< -o $@

build:
	mkdir -p build

test: build/test_correctness
	./build/test_correctness

clean:
	rm -rf build

.PHONY: all test clean
