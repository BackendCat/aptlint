// Feed one case at a time, delimited by a byte absent from cases.py.
use std::io::{self, Read};

fn summary(deps: Vec<Option<String>>) -> String {
    let count = deps.len();
    let first = deps.iter().position(Option::is_some).unwrap_or(0) + 1;
    let values = deps.into_iter().flatten().collect::<Vec<_>>().join(", ");
    if values.is_empty() { "lost".into() }
    else if count > 1 { format!("{values} ({first}/{count})") }
    else { values }
}

fn main() {
    let mut bytes = Vec::new();
    io::stdin().read_to_end(&mut bytes).unwrap();
    for record in bytes.split(|&b| b == 254) {
        let Ok(text) = std::str::from_utf8(record) else {
            println!("UTF-8 | UTF-8");
            continue;
        };
        let fast = text.parse::<deb822_fast::Deb822>()
            .map(|doc| summary(doc.iter().map(|p| p.get("Depends").map(String::from)).collect()))
            .unwrap_or_else(|_| "refuse".into());
        let lossless = text.parse::<deb822_lossless::Deb822>()
            .map(|doc| summary(doc.paragraphs().map(|p| p.get("Depends")).collect()))
            .unwrap_or_else(|_| "refuse".into());
        println!("{fast} | {lossless}");
    }
}
