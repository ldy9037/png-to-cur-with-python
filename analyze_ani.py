import struct
import sys


def read_chunk(f):
    """RIFF 청크 읽기"""
    chunk_id = f.read(4)
    if len(chunk_id) < 4:
        return None, None, None
    
    size_bytes = f.read(4)
    if len(size_bytes) < 4:
        return chunk_id, 0, b''
    
    size = struct.unpack('<I', size_bytes)[0]
    data = f.read(size)
    
    # 홀수 크기면 패딩 바이트 건너뛰기
    if size % 2 == 1:
        f.read(1)
    
    return chunk_id, size, data


def analyze_anih(data):
    """anih 청크 분석"""
    if len(data) < 36:
        return "데이터 부족"
    
    values = struct.unpack('<IIIIIIIIII', data[:40] if len(data) >= 40 else data + b'\x00' * (40 - len(data)))
    
    result = f"""
  cbSize:      {values[0]} bytes
  nFrames:     {values[1]} (프레임 수)
  nSteps:      {values[2]} (스텝 수)
  cx:          {values[3]} (너비)
  cy:          {values[4]} (높이)
  nBitCount:   {values[5]} (비트 수)
  nPlanes:     {values[6]} (평면 수)
  jifRate:     {values[7]} jiffies ({60/values[7] if values[7] > 0 else 0:.1f} FPS)
  flags:       0x{values[8]:08X}"""
    
    flags = values[8]
    flag_desc = []
    if flags & 0x1:
        flag_desc.append("AF_ICON")
    if flags & 0x2:
        flag_desc.append("AF_SEQUENCE")
    result += f" ({' | '.join(flag_desc) if flag_desc else 'None'})"
    result += f"\n  sequence:    {values[9]}"
    
    return result


def analyze_rate(data, nframes):
    """rate 청크 분석"""
    count = len(data) // 4
    if count != nframes:
        return f"\n  ⚠️ 경고: rate 개수({count})가 프레임 수({nframes})와 불일치!"
    
    rates = struct.unpack(f'<{count}I', data[:count*4])
    result = f"\n  프레임별 표시 시간 ({count}개):"
    for i, rate in enumerate(rates):
        fps = 60 / rate if rate > 0 else 0
        result += f"\n    [{i:2d}] {rate:3d} jiffies ({fps:5.1f} FPS)"
    return result


def analyze_seq(data, nframes):
    """seq 청크 분석"""
    count = len(data) // 4
    if count != nframes:
        return f"\n  ⚠️ 경고: seq 개수({count})가 프레임 수({nframes})와 불일치!"
    
    sequence = struct.unpack(f'<{count}I', data[:count*4])
    result = f"\n  재생 순서 ({count}개):"
    result += f"\n    {list(sequence)}"
    return result


def analyze_icon(data, index):
    """icon 청크 (CUR 파일) 분석"""
    if len(data) < 6:
        return f"\n  ⚠️ 데이터 부족 ({len(data)} bytes)"
    
    # ICONDIR 헤더
    reserved, img_type, count = struct.unpack('<HHH', data[:6])
    result = f"""
  ICONDIR:
    Reserved: {reserved}
    Type:     {img_type} ({'CUR' if img_type == 2 else 'ICO' if img_type == 1 else 'Unknown'})
    Count:    {count}"""
    
    if len(data) < 22:
        return result + f"\n  ⚠️ ICONDIRENTRY 데이터 부족"
    
    # ICONDIRENTRY
    w, h, colors, reserved2, hotspot_x, hotspot_y, size, offset = struct.unpack('<BBBBHHII', data[6:22])
    result += f"""
  ICONDIRENTRY:
    Width:     {w if w != 0 else 256}
    Height:    {h if h != 0 else 256}
    Colors:    {colors}
    Reserved:  {reserved2}
    Hotspot:   ({hotspot_x}, {hotspot_y})
    Size:      {size} bytes
    Offset:    {offset}"""
    
    # BITMAPINFOHEADER
    if len(data) >= offset + 40:
        bmp_data = data[offset:]
        bmp_size, bmp_w, bmp_h, planes, bitcount = struct.unpack('<IIIHHIIIIII', bmp_data[:40])[:5]
        result += f"""
  BITMAPINFOHEADER:
    Size:      {bmp_size}
    Width:     {bmp_w}
    Height:    {bmp_h} (실제: {bmp_h//2})
    Planes:    {planes}
    BitCount:  {bitcount}"""
    
    return result


def analyze_ani(filepath):
    """ANI 파일 전체 분석"""
    print(f"=" * 70)
    print(f"ANI 파일 분석: {filepath}")
    print(f"=" * 70)
    
    with open(filepath, 'rb') as f:
        # RIFF 헤더
        riff_id = f.read(4)
        riff_size = struct.unpack('<I', f.read(4))[0]
        form_type = f.read(4)
        
        print(f"\n[RIFF 컨테이너]")
        print(f"  ID:        {riff_id.decode('ascii', errors='ignore')}")
        print(f"  Size:      {riff_size} bytes")
        print(f"  Form Type: {form_type.decode('ascii', errors='ignore')}")
        
        if riff_id != b'RIFF' or form_type != b'ACON':
            print(f"\n⚠️ 유효하지 않은 ANI 파일!")
            return
        
        nframes = 0
        icon_count = 0
        
        # 청크 읽기
        while True:
            chunk_id, size, data = read_chunk(f)
            if chunk_id is None:
                break
            
            try:
                chunk_name = chunk_id.decode('ascii', errors='ignore')
            except:
                chunk_name = str(chunk_id)
            
            print(f"\n[{chunk_name}] ({size} bytes)")
            
            if chunk_id == b'anih':
                print(analyze_anih(data))
                # nFrames 추출
                if len(data) >= 8:
                    nframes = struct.unpack('<I', data[4:8])[0]
            
            elif chunk_id == b'rate':
                print(analyze_rate(data, nframes))
            
            elif chunk_id == b'seq ':
                print(analyze_seq(data, nframes))
            
            elif chunk_id == b'LIST':
                list_type = data[:4].decode('ascii', errors='ignore')
                print(f"  Type: {list_type}")
                
                if list_type == 'fram':
                    # fram 내부 icon 청크들 읽기
                    pos = 4
                    while pos < len(data):
                        if pos + 8 > len(data):
                            break
                        
                        icon_id = data[pos:pos+4]
                        icon_size = struct.unpack('<I', data[pos+4:pos+8])[0]
                        icon_data = data[pos+8:pos+8+icon_size]
                        
                        if icon_id == b'icon':
                            print(f"\n  [icon #{icon_count}] ({icon_size} bytes)")
                            print(analyze_icon(icon_data, icon_count))
                            icon_count += 1
                        
                        pos += 8 + icon_size
                        if icon_size % 2 == 1:
                            pos += 1
            
            elif chunk_id == b'icon':
                print(f"  [icon #{icon_count}]")
                print(analyze_icon(data, icon_count))
                icon_count += 1
            
            else:
                print(f"  데이터: {data[:32].hex() if len(data) > 0 else '(empty)'}{'...' if len(data) > 32 else ''}")
        
        print(f"\n" + "=" * 70)
        print(f"분석 완료: 총 {icon_count}개의 icon 청크 발견")
        print(f"=" * 70)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        analyze_ani(sys.argv[1])
    else:
        # 기본 파일
        import os
        if os.path.exists("image.ani"):
            analyze_ani("image.ani")
        else:
            print("사용법: python analyze_ani.py <파일경로>")
            print("또는 image.ani 파일을 현재 디렉토리에 배치하세요.")
