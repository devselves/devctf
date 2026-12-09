//! Corrupted-RSA-key recon (Gauntlet #1 and #2). Walks the PEM/DER of a
//! RSAPrivateKey and reports, per field, how much survived and where the
//! zeroed runs are — the leak structure that decides which Coppersmith variant
//! applies. This is the tractable, visual half of the attack; the lattice
//! solve itself stays in the python-flint solver.
//!
//! RSAPrivateKey ::= SEQUENCE { version, n, e, d, p, q, dp, dq, qinv }

/// Minimal base64 decoder (standard alphabet, ignores whitespace/newlines).
fn b64_decode(s: &str) -> Result<Vec<u8>, String> {
    fn val(c: u8) -> Option<u8> {
        match c {
            b'A'..=b'Z' => Some(c - b'A'),
            b'a'..=b'z' => Some(c - b'a' + 26),
            b'0'..=b'9' => Some(c - b'0' + 52),
            b'+' => Some(62),
            b'/' => Some(63),
            _ => None,
        }
    }
    let mut out = Vec::new();
    let mut acc = 0u32;
    let mut bits = 0u32;
    for &c in s.as_bytes() {
        if c == b'=' {
            break;
        }
        if let Some(v) = val(c) {
            acc = (acc << 6) | v as u32;
            bits += 6;
            if bits >= 8 {
                bits -= 8;
                out.push((acc >> bits) as u8);
            }
        }
    }
    Ok(out)
}

/// Strip PEM armor and base64-decode the body.
pub fn pem_to_der(pem: &str) -> Result<Vec<u8>, String> {
    let body: String = pem
        .lines()
        .filter(|l| !l.starts_with("-----"))
        .collect::<Vec<_>>()
        .join("");
    if body.is_empty() {
        return Err("no PEM body found".into());
    }
    b64_decode(&body)
}

/// A parsed DER length: (length value, number of bytes consumed by the length).
fn read_len(der: &[u8], i: usize) -> Result<(usize, usize), String> {
    let first = *der.get(i).ok_or("truncated length")?;
    if first & 0x80 == 0 {
        Ok((first as usize, 1))
    } else {
        let n = (first & 0x7f) as usize;
        if n == 0 || n > 4 {
            return Err(format!("unsupported long-form length ({n} bytes)"));
        }
        let mut len = 0usize;
        for k in 0..n {
            len = (len << 8) | *der.get(i + 1 + k).ok_or("truncated long length")? as usize;
        }
        Ok((len, 1 + n))
    }
}

/// One INTEGER field of the key, with a verdict on how corrupted it is.
pub struct Field {
    pub name: &'static str,
    pub len: usize,
    pub state: String,
}

/// Classify an INTEGER's bytes: fully intact, all-zero, or partially zeroed —
/// and for a partial, describe the surviving/zeroed runs (the leak map).
fn classify(name: &'static str, bytes: &[u8]) -> Field {
    // DER integers may carry a leading 0x00 sign byte; ignore it for "all zero".
    let significant: &[u8] = if bytes.first() == Some(&0) && bytes.len() > 1 {
        &bytes[1..]
    } else {
        bytes
    };
    let nz = significant.iter().filter(|&&b| b != 0).count();
    let total = significant.len();
    let zeroed = total - nz;

    // zeroed runs (byte offsets within the significant bytes, MSB first)
    let mut runs: Vec<(usize, usize)> = Vec::new();
    let mut start = None;
    for (idx, &b) in significant.iter().enumerate() {
        match (b == 0, start) {
            (true, None) => start = Some(idx),
            (false, Some(s)) => {
                runs.push((s, idx - 1));
                start = None;
            }
            _ => {}
        }
    }
    if let Some(s) = start {
        runs.push((s, total - 1));
    }
    let max_run = runs.iter().map(|&(a, b)| b - a + 1).max().unwrap_or(0);

    // A lone 0x00 is incidental — a random modulus or 0x010001 contains them.
    // A deliberately zeroed field shows up as all-zero or as long/multiple
    // runs. `version` is legitimately 0 in a two-prime key, not corruption.
    let state = if name == "version" {
        format!("v{} (normal)", significant.iter().map(|&b| b as u32).sum::<u32>())
    } else if nz == 0 {
        "ALL ZERO — destroyed".to_string()
    } else if max_run >= 4 || (runs.len() >= 2 && zeroed >= 8) {
        let runs_desc: Vec<String> = runs
            .iter()
            .map(|&(a, b)| {
                if a == b {
                    format!("byte {a}")
                } else {
                    format!("bytes {a}..{b} ({} B)", b - a + 1)
                }
            })
            .collect();
        format!(
            "LEAK — {nz}/{total} B known, {zeroed} zeroed: {}",
            runs_desc.join(", ")
        )
    } else {
        "intact".to_string()
    };
    Field {
        name,
        len: bytes.len(),
        state,
    }
}

/// Walk the RSAPrivateKey DER and classify every field.
pub fn recon(der: &[u8]) -> Result<Vec<Field>, String> {
    let mut i = 0usize;
    if *der.get(i).ok_or("empty DER")? != 0x30 {
        return Err("expected SEQUENCE (0x30) at start".into());
    }
    i += 1;
    let (_seqlen, consumed) = read_len(der, i)?;
    i += consumed;
    let names = [
        "version", "n", "e", "d", "p", "q", "dp", "dq", "qinv",
    ];
    let mut fields = Vec::new();
    for name in names {
        if i >= der.len() {
            break;
        }
        let tag = der[i];
        if tag != 0x02 {
            return Err(format!("expected INTEGER (0x02) for {name}, got {:#04x}", tag));
        }
        i += 1;
        let (len, consumed) = read_len(der, i)?;
        i += consumed;
        let bytes = der
            .get(i..i + len)
            .ok_or(format!("truncated INTEGER body for {name}"))?;
        fields.push(classify(name, bytes));
        i += len;
    }
    Ok(fields)
}

/// Recon a key file, returning the formatted field table lines.
pub fn recon_file(path: &str) -> Result<Vec<Field>, String> {
    let pem = std::fs::read_to_string(path).map_err(|e| format!("read {path}: {e}"))?;
    let der = pem_to_der(&pem)?;
    recon(&der)
}

/// Offline self-test: base64 + a hand-built tiny RSAPrivateKey DER parse.
pub fn selftest() -> Result<String, String> {
    if b64_decode("aGVsbG8=")? != b"hello" {
        return Err("base64 decode wrong".into());
    }
    // SEQUENCE { version=0, n-ish with a 4-byte zeroed run (leak),
    //            e-ish all-zero (destroyed) }
    let der = [
        0x30, 0x10, // SEQ len 16
        0x02, 0x01, 0x00, // version = 0
        0x02, 0x07, 0x00, 0xff, 0x00, 0x00, 0x00, 0x00, 0x11, // leak: 4-byte zero run
        0x02, 0x02, 0x00, 0x00, // all zero
    ];
    let fields = recon(&der)?;
    if fields.len() != 3 {
        return Err(format!("expected 3 fields, got {}", fields.len()));
    }
    if !fields[0].state.contains("normal") {
        return Err(format!("version should be normal, got {}", fields[0].state));
    }
    if !fields[1].state.contains("LEAK") {
        return Err(format!("field 1 should be a leak, got {}", fields[1].state));
    }
    if !fields[2].state.contains("ALL ZERO") {
        return Err(format!("field 2 should be all-zero, got {}", fields[2].state));
    }
    // a lone incidental 0x00 must NOT read as a leak
    let incidental = [
        0x30, 0x08, 0x02, 0x01, 0x00, 0x02, 0x03, 0x01, 0x00, 0x01, // e = 0x010001
    ];
    let f2 = recon(&incidental)?;
    if !f2[1].state.contains("intact") {
        return Err(format!("0x010001 should be intact, got {}", f2[1].state));
    }
    Ok("rsa-recon ok: base64 + DER walk + field classification".into())
}
