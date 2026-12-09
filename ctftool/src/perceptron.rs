//! Neuron Express 2D-0: recover a single perceptron's integer weights (w1, w2, b)
//! from its firing pattern over an integer grid, then it fires iff
//! w1*x + w2*y + b >= 0.
//!
//! Native Rust port of `neuron_express_2d0/solve.py`'s `find_weights`,
//! `verify`, and `check_monotone`. The live oracle probing (TCP) stays in the
//! python; this module reimplements the maths that turns a labelled grid into a
//! verified integer separator, with an offline self-test over thousands of
//! random perceptrons.

/// A labelled point: (x, y) -> fired?
pub type Labels = Vec<((i64, i64), bool)>;

/// Each row and column of a half-plane labelling must be monotone. If not, the
/// label reader upstream is misreading the oracle, not the maths.
pub fn check_monotone(labels: &Labels, lo: i64, hi: i64) -> bool {
    let n = (hi - lo + 1) as usize;
    let at = |x: i64, y: i64| -> i64 {
        labels
            .iter()
            .find(|&&((px, py), _)| px == x && py == y)
            .map(|&(_, v)| v as i64)
            .unwrap_or(0)
    };
    let monotone = |seq: &[i64]| -> bool {
        let mut up = false;
        let mut down = false;
        for w in seq.windows(2) {
            let d = w[1] - w[0];
            if d > 0 {
                up = true;
            }
            if d < 0 {
                down = true;
            }
        }
        !(up && down)
    };
    // rows (fixed x, varying y) and columns (fixed y, varying x)
    for x in lo..=hi {
        let row: Vec<i64> = (lo..=hi).map(|y| at(x, y)).collect();
        if !monotone(&row) {
            return false;
        }
    }
    for y in lo..=hi {
        let col: Vec<i64> = (lo..=hi).map(|x| at(x, y)).collect();
        if !monotone(&col) {
            return false;
        }
    }
    let _ = n;
    true
}

/// Find any integer (w1, w2, b) consistent with every label, smallest
/// max(|w1|,|w2|) first, preferring the smallest |b| in the feasible interval.
pub fn find_weights(labels: &Labels, max_r: i64) -> Option<(i64, i64, i64)> {
    let ones: Vec<(i64, i64)> = labels.iter().filter(|&&(_, v)| v).map(|&(p, _)| p).collect();
    let zeros: Vec<(i64, i64)> =
        labels.iter().filter(|&&(_, v)| !v).map(|&(p, _)| p).collect();
    if zeros.is_empty() {
        return Some((0, 0, 0)); // everything fires
    }
    if ones.is_empty() {
        return Some((0, 0, -1)); // nothing fires
    }
    for r in 1..=max_r {
        // candidate (a, b) weight vectors on the ring max(|a|,|b|) == r
        let mut best: Option<(i64, i64, i64, i64)> = None; // (abs_b, w1, w2, b)
        for a in -r..=r {
            for b in -r..=r {
                if a.max(-a).max(b.max(-b)) != r {
                    continue;
                }
                // need w.p + bias >= 0 for every 1, and < 0 for every 0
                let s1_min = ones.iter().map(|&(x, y)| a * x + b * y).min().unwrap();
                let s0_max = zeros.iter().map(|&(x, y)| a * x + b * y).max().unwrap();
                let bias_lo = -s1_min;
                let bias_hi = -s0_max - 1;
                if bias_lo <= bias_hi {
                    // pick the bias nearest zero inside [bias_lo, bias_hi]
                    let bias = 0i64.clamp(bias_lo, bias_hi);
                    let cand = (bias.abs(), a, b, bias);
                    if best.as_ref().map_or(true, |bst| cand.0 < bst.0) {
                        best = Some(cand);
                    }
                }
            }
        }
        if let Some((_, w1, w2, bias)) = best {
            return Some((w1, w2, bias));
        }
    }
    None
}

/// A candidate separator is correct iff it reproduces every label.
pub fn verify(labels: &Labels, w1: i64, w2: i64, b: i64) -> bool {
    labels
        .iter()
        .all(|&((x, y), v)| (w1 * x + w2 * y + b >= 0) == v)
}

/// Offline self-test: random perceptrons over a grid are recovered and verified.
pub fn selftest(trials: usize) -> Result<String, String> {
    let (lo, hi) = (-10i64, 10i64);
    // deterministic LCG, mirrors the python's seeded RNG spirit
    let mut state = 0x9e3779b97f4a7c15u64;
    let mut rand = |range: i64| -> i64 {
        state = state
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        let span = (2 * range + 1) as u64;
        ((state >> 33) % span) as i64 - range
    };
    for t in 0..trials {
        let r = [3i64, 10, 50, 1000][t % 4];
        let w1 = rand(r);
        let mut w2 = rand(r);
        let b = rand(r);
        if t % 7 == 0 {
            w2 = 0;
        }
        let mut labels: Labels = Vec::new();
        for x in lo..=hi {
            for y in lo..=hi {
                labels.push(((x, y), w1 * x + w2 * y + b >= 0));
            }
        }
        if !check_monotone(&labels, lo, hi) {
            return Err(format!("monotone check failed for ({w1},{w2},{b})"));
        }
        match find_weights(&labels, 60) {
            Some((a, bb, c)) if verify(&labels, a, bb, c) => {}
            other => {
                return Err(format!(
                    "no verified separator for ({w1},{w2},{b}); got {:?}",
                    other
                ))
            }
        }
    }
    Ok(format!(
        "perceptron ok: {} random half-planes recovered and verified",
        trials
    ))
}
