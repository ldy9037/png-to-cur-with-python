from PIL import Image
import struct
import os


def png_to_cur_with_hotspot(png_path, cur_path, hotspot_x, hotspot_y):
    """
    PNG 파일을 직접 읽어 CUR 파일을 생성합니다.
    
    Args:
        png_path (str): 입력 PNG 파일 경로.
        cur_path (str): 출력 CUR 파일 경로.
        hotspot_x (int): 핫스팟의 X 좌표.
        hotspot_y (int): 핫스팟의 Y 좌표.
    """
    try:
        img = Image.open(png_path)
        
        # RGBA 모드로 변환 (투명도 지원)
        if img.mode != 'RGBA':
            img = img.convert('RGBA')
        
        width, height = img.size
        
        # DIB 헤더 생성 (BITMAPINFOHEADER)
        dib_header = struct.pack('<IIIHHIIIIII',
            40,                 # 헤더 크기
            width,              # 너비
            height * 2,         # 높이 * 2 (AND 마스크 + XOR 마스크)
            1,                  # 색상 평면 수
            32,                 # 비트 수 (32비트 RGBA)
            0,                  # 압축 방식 (BI_RGB)
            0,                  # 이미지 크기 (0 = 압축 없음)
            0,                  # 수평 해상도
            0,                  # 수직 해상도
            0,                  # 색상 팔레트 수
            0                   # 중요한 색상 수
        )
        
        # XOR 마스크 (실제 이미지 데이터) - 상하 반전
        xor_data = bytearray()
        pixels = img.load()
        for y in range(height - 1, -1, -1):  # 하단부터 상단으로
            for x in range(width):
                r, g, b, a = pixels[x, y]
                # BGRA 순서로 저장
                xor_data.extend([b, g, r, a])
        
        # AND 마스크 (투명도 마스크) - 1비트, 상하 반전
        and_data = bytearray()
        row_size = ((width + 31) // 32) * 4  # 4바이트 정렬
        
        for y in range(height - 1, -1, -1):
            row = bytearray(row_size)
            for x in range(width):
                _, _, _, a = pixels[x, y]
                # 알파가 0이면 투명 (1), 아니면 불투명 (0)
                if a == 0:
                    byte_index = x // 8
                    bit_index = 7 - (x % 8)
                    row[byte_index] |= (1 << bit_index)
            and_data.extend(row)
        
        # ICONDIR 구조체 (6바이트)
        icondir = struct.pack('<HHH',
            0,      # Reserved (must be 0)
            2,      # Type (2 = CUR)
            1       # Number of images
        )
        
        # 전체 이미지 데이터 크기
        image_data_size = len(dib_header) + len(xor_data) + len(and_data)
        
        # ICONDIRENTRY 구조체 (16바이트)
        icondirentry = struct.pack('<BBBBHHII',
            width if width < 256 else 0,   # Width
            height if height < 256 else 0, # Height
            0,                              # Color count (0 for >8bpp)
            0,                              # Reserved
            hotspot_x,                      # Hotspot X
            hotspot_y,                      # Hotspot Y
            image_data_size,                # Image data size
            22                              # Image data offset (6 + 16)
        )
        
        # CUR 파일 생성
        cur_data = icondir + icondirentry + dib_header + xor_data + and_data
        
        with open(cur_path, 'wb') as f:
            f.write(cur_data)
        
        print(f"✅ 성공적으로 PNG를 CUR 파일로 변환했습니다.")
        print(f"   입력 파일: {png_path}")
        print(f"   출력 파일: {cur_path}")
        print(f"   이미지 크기: {width}x{height}")
        print(f"   설정된 핫스팟 좌표: ({hotspot_x}, {hotspot_y})")
        
    except FileNotFoundError:
        print(f"❌ 오류: 파일을 찾을 수 없습니다 - {png_path}")
    except Exception as e:
        print(f"❌ 변환 중 오류가 발생했습니다: {e}")


png_file = "image.png"  # 변환할 png 파일 이름
cur_file = "image.cur"  # 저장할 cur 파일 이름

hotspot_X = 165  # 커서의 클릭 지점이 될 X 좌표
hotspot_Y = 152
  # 커서의 클릭 지점이 될 Y 좌표

if os.path.exists(png_file):
    png_to_cur_with_hotspot(
        png_path=png_file,
        cur_path=cur_file,
        hotspot_x=hotspot_X,
        hotspot_y=hotspot_Y
    )