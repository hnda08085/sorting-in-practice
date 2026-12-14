// Benchmark driver.
//
// Usage:
//   bench --type u32|u64|f64 --dist <name>|sosd:<file> --n N
//         --algos a,b,c [--reps 5] [--seed 42] [--msd-cutoff 64] [--lsd-bits 8]
//         [--min-ms 20] [--mem] [--once]
//
// Methodology:
//   * the input is generated once (not timed);
//   * every algorithm is run once as warm-up and its output is checked against
//     std::sort (exact equality) -- a wrong result aborts the run;
//   * then `reps` repetitions; in each repetition the algorithm order is
//     shuffled (fixed seed) to spread out drift; each measurement copies the
//     input into the work buffer (not timed) and times only the sort call.
//     For small n a measurement sorts `batch` arrays, cycling through a pool of
//     distinct inputs, so that it lasts at least --min-ms; the reported value is
//     time per sort divided by n.
//   * --mem: run each algorithm once and report its peak extra resident memory
//     (ru_maxrss delta); intended to be run in a fresh process per algorithm.
#include <sys/resource.h>

#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "sip/algos.hpp"
#include "sip/gen.hpp"

using namespace sip;
using Clock = std::chrono::steady_clock;

struct Args {
    std::string type = "u64", dist = "uniform", algos = "std_sort", out;
    size_t n = 1 << 20, reps = 5, msd_cutoff = 64;
    uint64_t seed = 42;
    int lsd_bits = 8;
    double min_ms = 20;
    bool mem = false, once = false;
};

static Args parse(int argc, char** argv) {
    Args a;
    for (int i = 1; i < argc; ++i) {
        std::string k = argv[i];
        auto v = [&]() -> std::string {
            if (i + 1 >= argc) { std::cerr << "missing value for " << k << "\n"; std::exit(2); }
            return argv[++i];
        };
        if (k == "--type") a.type = v();
        else if (k == "--dist") a.dist = v();
        else if (k == "--algos") a.algos = v();
        else if (k == "--n") a.n = std::stoull(v());
        else if (k == "--reps") a.reps = std::stoull(v());
        else if (k == "--seed") a.seed = std::stoull(v());
        else if (k == "--msd-cutoff") a.msd_cutoff = std::stoull(v());
        else if (k == "--lsd-bits") a.lsd_bits = std::stoi(v());
        else if (k == "--min-ms") a.min_ms = std::stod(v());
        else if (k == "--mem") a.mem = true;
        else if (k == "--once") a.once = true;
        else { std::cerr << "unknown arg " << k << "\n"; std::exit(2); }
    }
    return a;
}

static std::vector<std::string> split(const std::string& s) {
    std::vector<std::string> r;
    std::stringstream ss(s);
    std::string t;
    while (std::getline(ss, t, ',')) if (!t.empty()) r.push_back(t);
    return r;
}

static long maxrss_kb() {
    rusage u;
    getrusage(RUSAGE_SELF, &u);
    return u.ru_maxrss;
}

template <class T>
static std::vector<T> make_input(const Args& a) {
    if (a.dist.rfind("sosd:", 0) == 0) return load_sosd_sample<T>(a.dist.substr(5), a.n, a.seed);
    return generate<T>(a.dist, a.n, a.seed);
}

template <class T>
static int run(const Args& a) {
    Tuning tn;
    tn.msd_cutoff = a.msd_cutoff;
    tn.lsd_bits = a.lsd_bits;
    auto reg = make_registry<T>(tn);
    auto names = split(a.algos);
    if (a.once) {  // for cachegrind: run one algorithm once; "noop" = baseline cost
        std::vector<T> input = make_input<T>(a);
        std::vector<T> work(input);
        if (names[0] != "noop") reg.at(names[0])(work.data(), a.n);
        volatile T sink = work[a.n / 2];
        (void)sink;
        return 0;
    }
    for (auto& nm : names)
        if (!reg.count(nm)) { std::cerr << "unknown algorithm " << nm << "\n"; return 2; }

    std::vector<T> input = make_input<T>(a);
    const size_t n = a.n;
    std::string dist_label = a.dist;
    if (dist_label.rfind("sosd:", 0) == 0) {  // label = file basename
        auto p = dist_label.find_last_of('/');
        dist_label = "sosd_" + dist_label.substr(p == std::string::npos ? 5 : p + 1);
    }

    if (a.mem) {
        std::vector<T> work(input);              // touch all pages
        long before = maxrss_kb();
        reg[names[0]](work.data(), n);
        long after = maxrss_kb();
        std::printf("%s,%s,%s,%zu,%ld\n", names[0].c_str(), a.type.c_str(), dist_label.c_str(), n,
                    after - before);
        return 0;
    }

    // reference result
    std::vector<T> ref(input);
    std::sort(ref.begin(), ref.end());

    // batch size so that one measurement lasts >= min_ms (estimated with std::sort)
    size_t batch = 1;
    {
        std::vector<T> w(input);
        auto t0 = Clock::now();
        std::sort(w.begin(), w.end());
        double ms = std::chrono::duration<double, std::milli>(Clock::now() - t0).count();
        if (ms < a.min_ms) batch = std::min<size_t>(size_t(a.min_ms / std::max(ms, 1e-4)) + 1, 100000);
    }

    // Pool of distinct inputs for small n: sorting the *same* small array again
    // and again lets the branch predictor memorize its branch outcomes, which
    // makes comparison sorts look several times faster than they are. Each
    // measurement therefore cycles through up to 2^22/n inputs generated with
    // different seeds (identical for deterministic distributions).
    std::vector<std::vector<T>> pool;
    pool.push_back(input);
    if (batch > 1) {  // (for SOSD: different random samples of the same file)
        size_t P = std::min<size_t>(batch, std::max<size_t>(1, (size_t(1) << 22) / n));
        for (size_t i = 1; i < P; ++i) {
            Args b = a;
            b.seed = a.seed + 1000003ULL * i;
            pool.push_back(make_input<T>(b));
        }
    }

    std::vector<T> work(n);
    // warm-up + correctness check
    for (auto& nm : names) {
        std::copy(input.begin(), input.end(), work.begin());
        reg[nm](work.data(), n);
        if (!std::equal(work.begin(), work.end(), ref.begin())) {
            std::fprintf(stderr, "INCORRECT OUTPUT: %s on %s %s n=%zu\n", nm.c_str(), a.type.c_str(),
                         dist_label.c_str(), n);
            return 1;
        }
    }

    Rng order_rng(a.seed ^ 0xabcdefULL);
    for (size_t rep = 0; rep < a.reps; ++rep) {
        std::vector<std::string> order = names;
        for (size_t i = order.size(); i > 1; --i) std::swap(order[i - 1], order[order_rng.below(i)]);
        for (auto& nm : order) {
            auto& fn = reg[nm];
            double total_ns = 0;
            for (size_t b = 0; b < batch; ++b) {
                const auto& in = pool[b % pool.size()];
                std::copy(in.begin(), in.end(), work.begin());
                auto t0 = Clock::now();
                fn(work.data(), n);
                auto t1 = Clock::now();
                total_ns += std::chrono::duration<double, std::nano>(t1 - t0).count();
            }
            if (!std::is_sorted(work.begin(), work.end())) {
                std::fprintf(stderr, "INCORRECT OUTPUT in timed run: %s\n", nm.c_str());
                return 1;
            }
            double per_sort = total_ns / double(batch);
            std::printf("%s,%s,%s,%zu,%llu,%zu,%.4f,%.0f,%zu\n", nm.c_str(), a.type.c_str(),
                        dist_label.c_str(), n, (unsigned long long)a.seed, rep, per_sort / double(n),
                        per_sort, batch);
        }
    }
    return 0;
}

int main(int argc, char** argv) {
    Args a = parse(argc, argv);
    if (a.n < 2) { std::cerr << "n must be >= 2\n"; return 2; }
    if (a.type == "u32") return run<uint32_t>(a);
    if (a.type == "u64") return run<uint64_t>(a);
    if (a.type == "f64") return run<double>(a);
    std::cerr << "unknown type " << a.type << "\n";
    return 2;
}
