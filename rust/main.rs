use std::env;
use std::process;

fn decode_nid(raw: &str) -> Result<String, &'static str> {
    let digits: Vec<u32> = raw.chars().filter(|c| c.is_ascii_digit()).filter_map(|c| c.to_digit(10)).collect();
    if digits.len() != 14 {
        return Err("Egyptian National ID must be 14 digits");
    }
    let century = match digits[0] {
        2 => 1900,
        3 => 2000,
        _ => return Err("Digit 1 must be 2 or 3"),
    };
    let year = century + digits[1] * 10 + digits[2];
    let month = digits[3] * 10 + digits[4];
    let day = digits[5] * 10 + digits[6];
    if month < 1 || month > 12 || day < 1 || day > 31 {
        return Err("Invalid birth month/day");
    }
    let weights = [2u32, 7, 6, 5, 4, 3, 2, 7, 6, 5, 4, 3, 2];
    let sum: u32 = (0..13).map(|i| digits[i] * weights[i]).sum();
    let rem = sum % 11;
    let mut chk = 11 - rem;
    if chk == 10 || chk == 11 {
        chk = 0;
    }
    let gender = if digits[12] % 2 == 1 { "male" } else { "female" };
    let chk_ok = digits[13] == chk;
    Ok(format!(
        "{{\"valid\":{},\"birth_date\":\"{:04}-{:02}-{:02}\",\"governorate_code\":\"{}{}\",\"gender\":\"{}\",\"expected_check\":{}}}",
        chk_ok, year, month, day, digits[7], digits[8], gender, chk
    ))
}

fn main() {
    let args: Vec<String> = env::args().collect();
    if args.len() < 2 || args[1] == "--version" {
        println!("nbrain-egypt-uhis 1.0.0 (Rust Native x64 - NBrain nbra.in)");
        return;
    }
    match decode_nid(&args[1]) {
        Ok(j) => println!("{}", j),
        Err(e) => {
            eprintln!("{{\"valid\":false,\"error\":\"{}\"}}", e);
            process::exit(1);
        }
    }
}
