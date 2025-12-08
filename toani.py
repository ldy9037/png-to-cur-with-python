from PIL import Image
import struct
import os
import io


def create_cur_file(img, hotspot_x=0, hotspot_y=0, max_size=128):
    """
    PIL 이미지를 완전한 CUR 파일 데이터로 변환합니다.
    
    Args:
        img: PIL Image 객체
        hotspot_x: 핫스팟 X 좌표
        hotspot_y: 핫스팟 Y 좌표
        max_size: 최대 크기 (기본값: 128)
    
    Returns:
        bytes: 완전한 CUR 파일 데이터
    """
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    
    # 이미지 크기가 max_size를 넘으면 리사이즈
    width, height = img.size
    if width > max_size or height > max_size:
        # 비율 유지하며 리사이즈
        img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
        width, height = img.size
        
        # 핫스팟 좌표도 비율에 맞게 조정
        if width != height:
            scale = min(max_size / width, max_size / height)
        else:
            scale = max_size / width
        hotspot_x = int(hotspot_x * scale)
        hotspot_y = int(hotspot_y * scale)
    
    # BITMAPINFOHEADER
    bmp_info_header = struct.pack('<IIIHHIIIIII',
        40,                 # 헤더 크기
        width,              # 너비
        height * 2,         # 높이 * 2 (XOR + AND 마스크)
        1,                  # 평면 수
        32,                 # 비트 수
        0,                  # 압축 (BI_RGB)
        0,                  # 이미지 크기
        0, 0, 0, 0          # 해상도, 팔레트
    )
    
    # XOR 마스크 (BGRA 형식, 하단부터)
    xor_data = bytearray()
    pixels = img.load()
    for y in range(height - 1, -1, -1):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            xor_data.extend([b, g, r, a])
    
    # AND 마스크 (1비트 투명도 마스크)
    and_row_size = ((width + 31) // 32) * 4
    and_data = bytearray()
    for y in range(height - 1, -1, -1):
        row = bytearray(and_row_size)
        for x in range(width):
            _, _, _, a = pixels[x, y]
            if a < 128:
                byte_index = x // 8
                bit_index = 7 - (x % 8)
                row[byte_index] |= (1 << bit_index)
        and_data.extend(row)
    
    # 이미지 데이터 (ICONIMAGE)
    image_data = bmp_info_header + xor_data + and_data
    
    # ICONDIRENTRY
    icon_dir_entry = struct.pack('<BBBBHHII',
        width if width < 256 else 0,   # 너비
        height if height < 256 else 0, # 높이
        0,                              # 팔레트 색상 수
        0,                              # 예약
        hotspot_x,                      # 핫스팟 X
        hotspot_y,                      # 핫스팟 Y
        len(image_data),                # 이미지 데이터 크기
        22                              # 이미지 오프셋 (6 + 16)
    )
    
    # ICONDIR (CUR 헤더)
    icon_dir = struct.pack('<HHH',
        0,      # 예약 (항상 0)
        2,      # 타입 (2 = CUR)
        1       # 이미지 개수
    )
    
    return icon_dir + icon_dir_entry + image_data


def gif_to_ani(gif_path, ani_path, hotspot_x=0, hotspot_y=0, frame_rate=10):
    """
    GIF 파일을 ANI (Animated Cursor) 파일로 변환합니다.
    
    Args:
        gif_path (str): 입력 GIF 파일 경로
        ani_path (str): 출력 ANI 파일 경로
        hotspot_x (int): 핫스팟의 X 좌표
        hotspot_y (int): 핫스팟의 Y 좌표
        frame_rate (int): 초당 프레임 수 (jiffies, 1 jiffy = 1/60초)
    """
    try:
        # GIF 열기 및 프레임 추출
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
        
        # 각 프레임을 CUR 파일로 변환 (최대 크기 128x128)
        cur_files = []
        base_name = os.path.splitext(ani_path)[0]
        for i, frame in enumerate(frames):
            print(f"프레임 {i+1}/{len(frames)} 변환 중...")
            cur_data = create_cur_file(frame, hotspot_x, hotspot_y, max_size=128)
            cur_files.append(cur_data)
            
            # 각 프레임을 개별 CUR 파일로도 저장 (테스트용)
            cur_filename = f"{base_name}_frame_{i:03d}.cur"
            with open(cur_filename, 'wb') as cf:
                cf.write(cur_data)
            print(f"  → 테스트 파일 저장: {cur_filename}")
        
        # ANI 파일 생성
        with open(ani_path, 'wb') as f:
            # RIFF 헤더 (나중에 크기 업데이트)
            f.write(b'RIFF')
            riff_size_pos = f.tell()
            f.write(struct.pack('<I', 0))  # 임시 크기
            f.write(b'ACON')
            
            # anih (ANI Header) 청크
            jiffies = int(60 / frame_rate) if frame_rate > 0 else 6

            anih_data = struct.pack('<IIIIIIIII',
                36,                 # 구조체 크기 (자기 자신 제외: 8×4=32, 하지만 표준은 36)
                len(frames),        # 프레임 수
                len(frames),        # 스텝 수
                0,                  # 너비 (0 = 자동)
                0,                  # 높이 (0 = 자동)
                0,                  # 비트 수
                0,                  # 평면 수 (0 또는 1)
                jiffies,            # jiffies (60분의 1초 단위)
                0x1                 # 플래그 (AF_ICON)
            )
            f.write(b'anih')
            f.write(struct.pack('<I', len(anih_data)))
            f.write(anih_data)
            
            # LIST fram 청크 (프레임 데이터)
            f.write(b'LIST')
            fram_size_pos = f.tell()
            f.write(struct.pack('<I', 0))  # 임시 크기
            f.write(b'fram')
            
            fram_start = f.tell()
            for i, cur_data in enumerate(cur_files):
                # icon 청크에 완전한 CUR 파일 저장
                f.write(b'icon')
                f.write(struct.pack('<I', len(cur_data)))
                f.write(cur_data)
                # 패딩 (짝수 바이트 정렬)
                if len(cur_data) % 2:
                    f.write(b'\0')
            
            fram_end = f.tell()
            fram_size = fram_end - fram_start
            
            # fram 크기 업데이트
            f.seek(fram_size_pos)
            f.write(struct.pack('<I', fram_size + 4))
            
            # RIFF 크기 업데이트
            riff_end = fram_end
            f.seek(riff_size_pos)
            f.write(struct.pack('<I', riff_end - 8))
        
        print(f"✓ ANI 파일이 생성되었습니다: {ani_path}")
        
    except Exception as e:
        print(f"✗ 오류 발생: {str(e)}")
        raise


if __name__ == "__main__":
    # 사용 예시
    gif_file = "image.gif"  # 입력 GIF 파일
    ani_file = "image.ani"  # 출력 ANI 파일
    
    if os.path.exists(gif_file):
        gif_to_ani(gif_file, ani_file, hotspot_x=9, hotspot_y=0, frame_rate=27)
    else:
        print(f"GIF 파일을 찾을 수 없습니다: {gif_file}")
        print("\n사용법:")
        print("gif_to_ani('input.gif', 'output.ani', hotspot_x=0, hotspot_y=0, frame_rate=10)")
