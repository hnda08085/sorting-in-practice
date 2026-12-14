// Correctness tests: every algorithm and every ablation variant is compared
// with std::sort (exact equality of the output, which also implies that the
// output is a permutation of the input) on all distributions, all key types,
// edge-case sizes, and adversarial-ish inputs (negative doubles, all-equal,
// sizes around the insertion-sort / radix cut-offs).
#include <algorithm>
#include <cstdio>
#include <string>
#include <vector>

#include "sip/algos.hpp"
#include "sip/gen.hpp"

using namespace sip;

static long failures = 0, checks = 0;

template <class T>
static void check(const std::string& algo, SortFn<T>& fn, std::vector<T> v, const std::string& what) {
    std::vector<T> ref(v);
    std::sort(ref.begin(), ref.end());
    fn(v.data(), v.size());
    ++checks;
    if (v != ref) {
        ++failures;
        std::printf("FAIL %s on %s (n=%zu)\n", algo.c_str(), what.c_str(), v.size());
    }
}

template <class T>
static void suite(const char* tname) {
    for (Tuning tn : {Tuning{64, 8}, Tuning{16, 11}, Tuning{256, 16}}) {
        auto reg = make_registry<T>(tn);
        std::vector<size_t> sizes = {2, 3, 4, 5, 7, 8, 15, 16, 17, 31, 33, 63, 64, 65, 100, 255, 256, 257,
                                     1000, 4097, 65537, 300000};
        for (auto& [name, fn] : reg) {
            for (auto& d : synthetic_dists())
                for (size_t n : sizes)
                    for (uint64_t seed : {1, 2})
                        check<T>(name, fn, generate<T>(d, n, seed), std::string(tname) + "/" + d);
            // all keys equal
            check<T>(name, fn, std::vector<T>(5000, T(7)), std::string(tname) + "/all_equal");
            // organ pipe
            std::vector<T> op(20000);
            for (size_t i = 0; i < op.size(); ++i) op[i] = T(i < op.size() / 2 ? i : op.size() - i);
            check<T>(name, fn, op, std::string(tname) + "/organ_pipe");
            // extremes of the key domain
            std::vector<T> ex = generate<T>("uniform", 5000, 9);
            ex[0] = std::numeric_limits<T>::max(); ex[1] = std::numeric_limits<T>::lowest(); ex[2] = T(0);
            check<T>(name, fn, ex, std::string(tname) + "/extremes");
            if constexpr (std::is_floating_point_v<T>) {  // negative, mixed-sign doubles
                Rng r(5);
                std::vector<T> neg(70000);
                for (auto& x : neg) x = (r.unit() - 0.5) * 1e6;
                check<T>(name, fn, neg, std::string(tname) + "/mixed_sign");
            }
        }
    }
}

int main() {
    suite<uint32_t>("u32");
    suite<uint64_t>("u64");
    suite<double>("f64");
    std::printf("%ld checks, %ld failures\n", checks, failures);
    return failures ? 1 : 0;
}
