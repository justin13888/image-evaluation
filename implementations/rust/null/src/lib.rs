/// A copy that ends in a checksum, so the compiler cannot skip reading the input.
pub fn copy(input: &[u8]) -> Vec<u8> {
    let mut output = input.to_vec();
    if let Some(end) = output.last_chunk_mut::<4>() {
        *end = crc32fast::hash(input).to_le_bytes();
    }
    output
}
