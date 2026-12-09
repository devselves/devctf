//! Nimbus cipher + Furman's differential attack (Gauntlet #3 / picoCTF "Clouds").
//!
//! Native Rust port of `The Gauntlet/3/standalone_solve.py`. The cipher is a
//! 5-round, 64-bit block cipher; each round does XOR-key, reverse 64 bits,
//! multiply by an odd constant mod 2^64. The whole security sits in the
//! multiply, and the magic difference DELTA = 2^63 - 2 (a palindrome with LSB
//! 0) linearises it: for even A,B,  A^B = DELTA  <=>  A+B = DELTA. That yields a
//! one-round characteristic DELTA -> DELTA with p ~= 1/2, division mod 2^64
//! recovers each round key up to two undetermined bits, and a 4-way DFS per
//! round plus exact re-encryption against known (pt,ct) pairs pins the key.
//!
//! This module reimplements the cipher primitives and the offline crack. The
//! live gather (TCP chosen-plaintext oracle) is left to the python solver; here
//! we prove correctness fully offline against the keys and flag ciphertext the
//! writeup recovered.

const MASK: u64 = u64::MAX;
pub const DELTA: u64 = (1u64 << 63) - 2; // 0x7FFFFFFFFFFFFFFE
const M: u64 = (1u64 << 62) - 1; // DELTA = 2*M, M odd, M^2 == 1 (mod 2^63)
const MOD63: u64 = 1u64 << 63;

/// Recovered round keys k0..k4 (from writeup #3).
pub const KEYS: [u64; 5] = [
    0x747ca051c936ae5d,
    0x6d4d88097ee0da2b,
    0xd0bcfb256becdf2c,
    0x6d4e47522fb44bd1,
    0x205bb4c07188a9ac,
];

/// The flag ciphertext: aed8ab4639466d3a71966e2e770e4637 (two 64-bit blocks).
pub const FLAG_CT: [u64; 2] = [0xaed8ab4639466d3a, 0x71966e2e770e4637];

/// 64-bit reversal — the cipher's `g`.
#[inline]
pub fn g(x: u64) -> u64 {
    x.reverse_bits()
}

/// Modular inverse of an odd value mod 2^64 (Newton's method, 6 iterations
/// suffice for 64 bits).
fn inv_odd(a: u64) -> u64 {
    debug_assert!(a & 1 == 1, "inverse only exists for odd values mod 2^64");
    let mut x = a; // x == a^{-1} mod 2^3
    for _ in 0..5 {
        x = x.wrapping_mul(2u64.wrapping_sub(a.wrapping_mul(x)));
    }
    x
}

#[inline]
fn mul(a: u64, b: u64) -> u64 {
    a.wrapping_mul(b)
}

/// One encryption round: XOR key, reverse, multiply by (key|1).
#[inline]
pub fn r_enc(x: u64, k: u64) -> u64 {
    mul(g((x ^ k) & MASK), k | 1)
}

/// Full encryption over the 5 round keys.
pub fn enc(mut x: u64, keys: &[u64]) -> u64 {
    for &k in keys {
        x = r_enc(x, k);
    }
    x
}

/// Invert one round given its key: peel = g(C * inv(k|1)) ^ k.
#[inline]
pub fn peel(c: u64, k: u64) -> u64 {
    g(mul(c, inv_odd(k | 1))) ^ k
}

/// Decrypt one block over all 5 round keys.
pub fn dec_block(mut c: u64, keys: &[u64]) -> u64 {
    for &k in keys.iter().rev() {
        c = peel(c, k);
    }
    c
}

// ---------- the attack (offline crack from gathered pairs) ----------

/// Vote for `K mod 2^63` from a set of ciphertext pairs, Furman's filter.
fn vote(pairs: &[(u64, u64)]) -> std::collections::HashMap<u64, u32> {
    let mut v = std::collections::HashMap::new();
    let mut qual = 0u32;
    for &(c1, c2) in pairs {
        if c1 & 1 == 0 && c2 & 1 == 0 && ((c1 ^ c2) & 3) == 2 {
            qual += 1;
            let s = c1.wrapping_add(c2);
            let cand = mul(M, s >> 1) % MOD63;
            *v.entry(cand).or_insert(0) += 1;
        }
    }
    if std::env::var("CTF_NIMBUS_DEBUG").is_ok() {
        eprintln!("    [dbg] vote: {} qualifying of {} pairs, {} distinct cands", qual, pairs.len(), v.len());
    }
    v
}

/// Candidate round keys (top `topn` votes, each expanded 4 ways for the two
/// undetermined bits: top bit of K, and LSB of the real key).
fn kcands(pairs: &[(u64, u64)], topn: usize) -> Vec<(u64, u32)> {
    let mut counts: Vec<(u64, u32)> = vote(pairs).into_iter().collect();
    counts.sort_by(|a, b| b.1.cmp(&a.1));
    let mut out = Vec::new();
    for &(kmod, cnt) in counts.iter().take(topn) {
        for hib in [0u64, MOD63] {
            for lob in [0u64, 1u64] {
                out.push(((kmod | hib) ^ lob, cnt));
            }
        }
    }
    out
}

/// Recursive crack: peel round by round, verify the full key guess at the leaf
/// against the known (pt, ct) pairs. Returns keys k0..k4 on success.
pub fn crack(pairs: &[(u64, u64)], known: &[(u64, u64)], max_rounds: usize) -> Option<Vec<u64>> {
    fn go(
        pairs: &[(u64, u64)],
        nrounds: usize,
        total: usize,
        known: &[(u64, u64)],
        acc: &mut Vec<u64>,
    ) -> Option<Vec<u64>> {
        if nrounds == 0 {
            let keys: Vec<u64> = acc.iter().rev().cloned().collect();
            if known.iter().all(|&(p, c)| enc(p, &keys) == c) {
                return Some(keys);
            }
            return None;
        }
        let threshold = std::cmp::max(3u32, 1u32 << (total - nrounds));
        let cands = kcands(pairs, 2);
        if std::env::var("CTF_NIMBUS_DEBUG").is_ok() {
            let top: Vec<u32> = cands.iter().map(|c| c.1).take(8).collect();
            eprintln!(
                "  [dbg] round {} threshold {} top-counts {:?}",
                total - nrounds + 1,
                threshold,
                top
            );
        }
        for (k, cnt) in cands {
            if cnt < threshold {
                continue;
            }
            let peeled: Vec<(u64, u64)> =
                pairs.iter().map(|&(a, b)| (peel(a, k), peel(b, k))).collect();
            acc.push(k);
            if let Some(r) = go(&peeled, nrounds - 1, total, known, acc) {
                return Some(r);
            }
            acc.pop();
        }
        None
    }
    let mut acc = Vec::new();
    go(pairs, max_rounds, max_rounds, known, &mut acc)
}

/// Decrypt the flag ciphertext with the given keys, as ASCII bytes.
pub fn decrypt_flag(keys: &[u64]) -> String {
    let mut out = Vec::new();
    for &c in FLAG_CT.iter() {
        out.extend_from_slice(&dec_block(c, keys).to_be_bytes());
    }
    String::from_utf8_lossy(&out).into_owned()
}

/// Run the crack against fresh synthetic oracle draws; return (hits, attempts).
/// Each draw seeds a distinct LCG, builds `npairs` (p, p^DELTA) ciphertext
/// pairs plus known (pt,ct) pairs, and cracks. Used by the selftest to
/// distinguish a correctness regression (0 hits) from the characteristic's
/// ordinary probabilistic misses.
pub fn crack_hit_rate(attempts: usize, npairs: usize) -> (usize, usize) {
    let mut hits = 0;
    for a in 0..attempts {
        let mut state = 0x243f6a8885a308d3u64 ^ (a as u64).wrapping_mul(0x9e3779b97f4a7c15);
        // Full 64-bit output (splitmix64 finalizer). A truncating `state >> 1`
        // would force bit 63 = 0 on every plaintext, which collapses the
        // Δ characteristic for keys whose top bit is 0 — a selftest-only trap,
        // not a flaw in the attack.
        let mut rng = || {
            state = state
                .wrapping_mul(6364136223846793005)
                .wrapping_add(1442695040888963407);
            let mut z = state;
            z = (z ^ (z >> 30)).wrapping_mul(0xbf58476d1ce4e5b9);
            z = (z ^ (z >> 27)).wrapping_mul(0x94d049bb133111eb);
            z ^ (z >> 31)
        };
        let mut pairs = Vec::with_capacity(npairs);
        for _ in 0..npairs {
            let p = rng();
            pairs.push((enc(p, &KEYS), enc(p ^ DELTA, &KEYS)));
        }
        let known: Vec<(u64, u64)> =
            (0..6).map(|_| rng()).map(|p| (p, enc(p, &KEYS))).collect();
        if matches!(crack(&pairs, &known, 5), Some(k) if k == KEYS) {
            hits += 1;
        }
    }
    (hits, attempts)
}

/// Offline self-test: the cipher round-trips, and the recovered keys decrypt
/// the flag ciphertext to the known flag and re-encrypt it exactly.
pub fn selftest() -> Result<String, String> {
    // 1) round-trip on random-ish values
    for &x in &[0u64, 1, DELTA, 0xdeadbeefcafef00d, u64::MAX, 0x0123456789abcdef] {
        let c = enc(x, &KEYS);
        if dec_block(c, &KEYS) != x {
            return Err(format!("round-trip failed for {:#018x}", x));
        }
    }
    // 2) flag decrypts to the known plaintext
    let flag = decrypt_flag(&KEYS);
    if flag != "19d12c1185055ae2" {
        return Err(format!("flag mismatch: got {:?}", flag));
    }
    // 3) re-encrypting the flag plaintext reproduces the ciphertext exactly
    for (i, chunk) in flag.as_bytes().chunks(8).enumerate() {
        let mut b = [0u8; 8];
        b.copy_from_slice(chunk);
        if enc(u64::from_be_bytes(b), &KEYS) != FLAG_CT[i] {
            return Err(format!("re-encrypt block {} mismatch", i));
        }
    }
    // 4) the crack recovers the keys from synthetic oracle pairs. The
    // characteristic is probabilistic (~85-90% per draw per the writeup), so,
    // exactly like the real solver, retry with fresh pairs — pass if any draw
    // succeeds, and report the hit rate so a correctness regression (0/N)
    // looks different from ordinary bad luck.
    let (hits, attempts) = crack_hit_rate(8, 600);
    if hits == 0 {
        return Err(format!(
            "crack recovered the keys 0/{} synthetic draws — not bad luck, a regression",
            attempts
        ));
    }
    Ok(format!(
        "nimbus ok: round-trip + flag decrypt ({}) + exact re-encrypt + 5-round crack ({}/{} draws)",
        flag, hits, attempts
    ))
}
