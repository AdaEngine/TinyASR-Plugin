//! One recognition session per process. Only framed recognition events go to stdout.
use std::io::{self, Read, Write};
use tinyasr::{Models, Session};

fn reply(out: &mut impl Write, json: &str) -> io::Result<()> {
    if json.len() > 262_144 {
        return Err(io::ErrorKind::InvalidData.into());
    }
    out.write_all(&(json.len() as u32).to_le_bytes())?;
    out.write_all(json.as_bytes())?;
    out.flush()
}

fn run() -> Result<(), Box<dyn std::error::Error>> {
    let language = std::env::args().nth(1).ok_or("language")?;
    if !matches!(language.as_str(), "en" | "ru" | "uk") || tinyasr::version() != 10 {
        return Err("unsupported".into());
    }
    let models = Models::load_file("en-ru-uk.tzf", "silero_vad.onnx")?;
    let mut session = Session::new(&models, &language, Default::default())?;
    let mut input = io::stdin().lock();
    let mut output = io::stdout().lock();
    reply(&mut output, r#"{"ready":1}"#)?;
    let mut bytes = [0_u8; 16384];
    let mut samples = [0_f32; 4096];
    loop {
        let mut size = [0_u8; 4];
        input.read_exact(&mut size)?;
        let n = u32::from_le_bytes(size) as usize;
        if n == 0 {
            reply(&mut output, &tinyasr::events_json(&session.finish()))?;
            return Ok(());
        }
        if n > bytes.len() || n % 4 != 0 {
            return Err("invalid size".into());
        }
        input.read_exact(&mut bytes[..n])?;
        for (sample, chunk) in samples.iter_mut().zip(bytes[..n].chunks_exact(4)) {
            *sample = f32::from_le_bytes(chunk.try_into()?);
            if !(-1.0..=1.0).contains(sample) {
                return Err("invalid sample".into());
            }
        }
        reply(&mut output, &tinyasr::events_json(&session.push(&samples[..n / 4])))?;
    }
}

fn main() {
    // Drop diagnostics rather than risking a transcript or path in the parent log.
    if run().is_err() {
        std::process::exit(1);
    }
}
