from PIL import Image
import struct
import os
import io


def create_cur_file(img, hotspot_x=0, hotspot_y=0, max_size=320):
    
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    
    width, height = img.size
    if width > max_size or height > max_size:
   
        img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        width, height = img.size

        if width != height:
            scale = min(max_size / width, max_size / height)
        else:
            scale = max_size / width
        hotspot_x = int(hotspot_x * scale)
        hotspot_y = int(hotspot_y * scale)
    
    bmp_info_header = struct.pack('<IIIHHIIIIII',
        40,                 
        width,              
        height * 2,         
        1,                  
        32,                 
        0,                  
        0,                  
        0, 0, 0, 0          
    )
    
    xor_data = bytearray()
    pixels = img.load()
    for y in range(height - 1, -1, -1):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            xor_data.extend([b, g, r, a])
    
    and_row_size = ((width + 31) // 32) * 4
    and_data = bytearray()
    for y in range(height - 1, -1, -1):
        row = bytearray(and_row_size)
        for x in range(width):
            _, _, _, a = pixels[x, y]
            if a < 320:
                byte_index = x // 8
                bit_index = 7 - (x % 8)
                row[byte_index] |= (1 << bit_index)
        and_data.extend(row)
    
    image_data = bmp_info_header + xor_data + and_data
    
    icon_dir_entry = struct.pack('<BBBBHHII',
        width if width < 256 else 0,   
        height if height < 256 else 0, 
        0,                             
        0,                             
        hotspot_x,                     
        hotspot_y,                     
        len(image_data),               
        22                             
    )
    
    icon_dir = struct.pack('<HHH',
        0,      
        2,      
        1       
    )
    
    return icon_dir + icon_dir_entry + image_data


def gif_to_ani(gif_path, ani_path, hotspot_x=0, hotspot_y=0, frame_rate=10):

    try:
        frames = []
        with Image.open(gif_path) as gif:
            try:
                while True:
                    frame = gif.copy()
                    if frame.mode != 'RGBA':
                        frame = frame.convert('RGBA')
                    frames.append(frame)
                    gif.seek(gif.tell() + 1)
            except EOFError:
                pass
        
        if not frames:
            raise ValueError("GIF 파일에 프레임이 없습니다.")
        
        print(f"총 {len(frames)}개의 프레임을 추출했습니다.")
        
        cur_files = []
        base_name = os.path.splitext(ani_path)[0]
        for i, frame in enumerate(frames):
            print(f"프레임 {i+1}/{len(frames)} 변환 중...")
            cur_data = create_cur_file(frame, hotspot_x, hotspot_y, max_size=320)
            cur_files.append(cur_data)
            
            cur_filename = f"{base_name}_frame_{i:03d}.cur"
            with open(cur_filename, 'wb') as cf:
                cf.write(cur_data)
            print(f"  → 테스트 파일 저장: {cur_filename}")
        
        with open(ani_path, 'wb') as f:
            f.write(b'RIFF')
            riff_size_pos = f.tell()
            f.write(struct.pack('<I', 0))
            f.write(b'ACON')
            
            jiffies = int(60 / frame_rate) if frame_rate > 0 else 6

            anih_data = struct.pack('<IIIIIIIII',
                36,                 
                len(frames),        
                len(frames),        
                0,                  
                0,                  
                0,                  
                0,                  
                jiffies,            
                0x1                 
            )
            f.write(b'anih')
            f.write(struct.pack('<I', len(anih_data)))
            f.write(anih_data)
            
            f.write(b'LIST')
            fram_size_pos = f.tell()
            f.write(struct.pack('<I', 0))  # 임시 크기
            f.write(b'fram')
            
            fram_start = f.tell()
            for i, cur_data in enumerate(cur_files):
                f.write(b'icon')
                f.write(struct.pack('<I', len(cur_data)))
                f.write(cur_data)

                if len(cur_data) % 2:
                    f.write(b'\0')
            
            fram_end = f.tell()
            fram_size = fram_end - fram_start
            
            f.seek(fram_size_pos)
            f.write(struct.pack('<I', fram_size + 4))
            
            riff_end = fram_end
            f.seek(riff_size_pos)
            f.write(struct.pack('<I', riff_end - 8))
        
        print(f"✓ ANI 파일이 생성되었습니다: {ani_path}")
        
    except Exception as e:
        print(f"✗ 오류 발생: {str(e)}")
        raise


if __name__ == "__main__":
    gif_file = "image.gif"
    ani_file = "image.ani"
    
    if os.path.exists(gif_file):
        gif_to_ani(gif_file, ani_file, hotspot_x=9, hotspot_y=0, frame_rate=27)
    else:
        print(f"GIF 파일을 찾을 수 없습니다: {gif_file}")
        print("\n사용법:")
        print("gif_to_ani('input.gif', 'output.ani', hotspot_x=0, hotspot_y=0, frame_rate=10)")
