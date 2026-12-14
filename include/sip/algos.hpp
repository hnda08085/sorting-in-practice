// Registry of all competitors and ablation variants.
#pragma once
#include <algorithm>
#include <functional>
#include <map>
#include <string>
#include <vector>

#include "ips4o.hpp"
#include "pdqsort.h"
#include "quicksort.hpp"
#include "radix_lsd.hpp"
#include "radix_msd.hpp"

namespace sip {

struct Tuning {           // values chosen on the training set (see scripts/tune.sh)
    size_t msd_cutoff = 64;
    int lsd_bits = 8;
};

template <class T>
using SortFn = std::function<void(T*, size_t)>;

template <class T>
std::map<std::string, SortFn<T>> make_registry(const Tuning& tn) {
    std::map<std::string, SortFn<T>> m;
    // ---- library baselines -------------------------------------------------
    m["std_sort"] = [](T* a, size_t n) { std::sort(a, a + n); };
    m["pdqsort"] = [](T* a, size_t n) { pdqsort(a, a + n); };  // branchless for arithmetic keys
    m["ips4o"] = [](T* a, size_t n) { ips4o::sort(a, a + n); };  // sequential IPS4o
    // ---- our implementations -----------------------------------------------
    m["quicksort"] = [](T* a, size_t n) { textbook_quicksort(a, n); };
    m["lsd_radix"] = [tn](T* a, size_t n) { LsdConfig c; c.digit_bits = tn.lsd_bits; lsd_radix_sort(a, n, c); };
    m["msd_radix"] = [tn](T* a, size_t n) { MsdConfig c; c.cutoff = tn.msd_cutoff; msd_radix_sort(a, n, c); };
    // ---- ablation variants (one component changed at a time) ---------------
    m["pdqsort_branchy"] = [](T* a, size_t n) {
        if (n > 1)
            pdqsort_detail::pdqsort_loop<T*, std::less<T>, false>(a, a + n, std::less<T>(),
                                                                  pdqsort_detail::log2(n));
    };
    m["lsd_noskip"] = [tn](T* a, size_t n) { LsdConfig c; c.digit_bits = tn.lsd_bits; c.skip_trivial = false; lsd_radix_sort(a, n, c); };
    m["lsd_perpasshist"] = [tn](T* a, size_t n) { LsdConfig c; c.digit_bits = tn.lsd_bits; c.onepass_hist = false; lsd_radix_sort(a, n, c); };
    m["lsd_prealloc"] = [tn](T* a, size_t n) {  // scratch buffer allocated and touched once, reused
        static std::vector<T> buf;
        if (buf.size() < n) buf.assign(n, T(0));
        LsdConfig c; c.digit_bits = tn.lsd_bits; c.scratch = buf.data(); lsd_radix_sort(a, n, c);
    };
    for (int b : {8, 11, 16})
        m["lsd_b" + std::to_string(b)] = [b](T* a, size_t n) { LsdConfig c; c.digit_bits = b; lsd_radix_sort(a, n, c); };
    m["msd_noskip"] = [tn](T* a, size_t n) { MsdConfig c; c.cutoff = tn.msd_cutoff; c.skip_trivial = false; msd_radix_sort(a, n, c); };
    for (size_t k : {1, 16, 32, 64, 128, 256})
        m["msd_cut" + std::to_string(k)] = [k](T* a, size_t n) { MsdConfig c; c.cutoff = k; msd_radix_sort(a, n, c); };
    m["quicksort_nomed3"] = [](T* a, size_t n) { QsConfig c; c.median3 = false; textbook_quicksort(a, n, c); };
    m["quicksort_nocutoff"] = [](T* a, size_t n) { QsConfig c; c.cutoff = 1; textbook_quicksort(a, n, c); };
    return m;
}

}  // namespace sip
