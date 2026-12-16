use image::imageops::FilterType;

/// Decode and convert an image to a 384-dot-wide ESC/POS raster bitmap.
/// Rejects oversized input and excessive output dimensions.
pub fn format_thermal_bitmap(data:&[u8])->Option<Vec<u8>>{
    const WIDTH:u32=384; const MAX_INPUT:usize=20*1024*1024; const MAX_HEIGHT:u32=4096;
    if data.is_empty()||data.len()>MAX_INPUT{return None}
    let img=image::load_from_memory(data).ok()?;
    if img.width()==0||img.height()==0{return None}
    let height=((WIDTH as f64*img.height() as f64/img.width() as f64).round() as u32).max(1);
    if height>MAX_HEIGHT||height>u16::MAX as u32{return None}
    let gray=img.resize_exact(WIDTH,height,FilterType::Triangle).to_luma8();
    let row_bytes=(WIDTH+7)/8; let mut out=Vec::with_capacity(13+(row_bytes*height) as usize+6);
    out.extend_from_slice(&[0x1b,0x40,0x1b,0x61,0x01,0x1d,0x76,0x30,0x00]);
    out.extend_from_slice(&(row_bytes as u16).to_le_bytes());out.extend_from_slice(&(height as u16).to_le_bytes());
    for y in 0..height{for xb in 0..row_bytes{let mut byte=0u8;for bit in 0..8{let x=xb*8+bit;if x<WIDTH&&gray.get_pixel(x,y)[0]<128{byte|=1<<(7-bit)}}out.push(byte)}}
    out.extend_from_slice(&[0x1b,0x64,0x02,0x1d,0x56,0x00]);Some(out)
}
#[cfg(test)]mod tests{
 use super::*;use image::{DynamicImage,ImageOutputFormat,Rgb,RgbImage};use std::io::Cursor;
 #[test]fn creates_expected_raster_header_and_length(){let img=DynamicImage::ImageRgb8(RgbImage::from_pixel(8,4,Rgb([0,0,0])));let mut c=Cursor::new(Vec::new());img.write_to(&mut c,ImageOutputFormat::Png).unwrap();let out=format_thermal_bitmap(c.get_ref()).unwrap();assert_eq!(&out[5..13],&[0x1d,0x76,0x30,0,48,0,192,0]);assert_eq!(out.len(),13+48*192+6);}
 #[test]fn rejects_empty(){assert!(format_thermal_bitmap(&[]).is_none());}
}
