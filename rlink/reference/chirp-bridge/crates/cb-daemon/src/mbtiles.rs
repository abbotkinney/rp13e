use rusqlite::{params,Connection,OpenFlags};
use std::sync::{Mutex,OnceLock};
static DB:OnceLock<Mutex<Option<Connection>>>=OnceLock::new();
fn db()->&'static Mutex<Option<Connection>>{DB.get_or_init(||Mutex::new(None))}
pub fn init_mbtiles(path:&str)->Result<(),rusqlite::Error>{let conn=Connection::open_with_flags(path,OpenFlags::SQLITE_OPEN_READ_ONLY)?;let mut guard=db().lock().map_err(|_|rusqlite::Error::InvalidQuery)?;*guard=Some(conn);Ok(())}
/// Fetch standard XYZ coordinates from an MBTiles database (which stores TMS rows).
pub fn get_tile(z:u8,x:u32,y:u32)->Option<Vec<u8>>{
 let dim=1u32.checked_shl(u32::from(z))?;if x>=dim||y>=dim{return None}let tms_y=dim.checked_sub(1)?.checked_sub(y)?;
 let guard=db().lock().ok()?;let conn=guard.as_ref()?;
 let mut stmt=conn.prepare("SELECT tile_data FROM tiles WHERE zoom_level=?1 AND tile_column=?2 AND tile_row=?3").ok()?;
 let mut rows=stmt.query(params![i64::from(z),i64::from(x),i64::from(tms_y)]).ok()?;rows.next().ok()??.get(0).ok()
}
#[cfg(test)]mod tests{
 use super::*;
 #[test]fn xyz_y_is_converted_to_tms(){let conn=Connection::open_in_memory().unwrap();conn.execute("CREATE TABLE tiles(zoom_level INTEGER,tile_column INTEGER,tile_row INTEGER,tile_data BLOB)",[]).unwrap();conn.execute("INSERT INTO tiles VALUES(2,1,2,X'89504E47')",[]).unwrap();*db().lock().unwrap()=Some(conn);assert_eq!(get_tile(2,1,1),Some(vec![0x89,0x50,0x4e,0x47]));assert_eq!(get_tile(2,4,1),None);}
}
