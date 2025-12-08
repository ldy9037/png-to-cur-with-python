import struct
import sys


def read_chunk_header(f):
    """청크 ID와 크기 읽기"""
    chunk_id = f.read(4)
    if len(chunk_id) < 4:
        return None, None
    size = struct.unpack('<I', f.read(4))[0]
    return chunk_id, size


def compare_ani_files(file1, file2):
    """두 ANI 파일을 상세히 비교"""
    print("=" * 80)
    print(f"ANI 파일 상세 비교: {file1} vs {file2}")
    print("=" * 80)
    
    with open(file1, 'rb') as f1, open(file2, 'rb') as f2:
        # RIFF 헤더 비교
        print("\n[1] RIFF 헤더 비교")
        print("-" * 80)
        
        riff1_id = f1.read(4)
        riff1_size = struct.unpack('<I', f1.read(4))[0]
        riff1_type = f1.read(4)
        
        riff2_id = f2.read(4)
        riff2_size = struct.unpack('<I', f2.read(4))[0]
        riff2_type = f2.read(4)
        
        print(f"{'항목':<20} {file1:<30} {file2:<30}")
        print(f"{'RIFF ID':<20} {riff1_id.decode():<30} {riff2_id.decode():<30}")
        print(f"{'RIFF Size':<20} {riff1_size:<30} {riff2_size:<30}")
        print(f"{'Form Type':<20} {riff1_type.decode():<30} {riff2_type.decode():<30}")
        
        # anih 청크 비교
        print("\n[2] anih 청크 비교")
        print("-" * 80)
        
        chunk1_id, chunk1_size = read_chunk_header(f1)
        chunk2_id, chunk2_size = read_chunk_header(f2)
        
        if chunk1_id == b'anih' and chunk2_id == b'anih':
            anih1_data = f1.read(chunk1_size)
            anih2_data = f2.read(chunk2_size)
            
            # 패딩 처리
            if chunk1_size % 2 == 1:
                f1.read(1)
            if chunk2_size % 2 == 1:
                f2.read(1)
            
            print(f"{'항목':<20} {file1:<30} {file2:<30} {'일치?':<10}")
            print(f"{'청크 ID':<20} {chunk1_id.decode():<30} {chunk2_id.decode():<30} {'✓' if chunk1_id == chunk2_id else '✗':<10}")
            print(f"{'청크 크기':<20} {chunk1_size:<30} {chunk2_size:<30} {'✓' if chunk1_size == chunk2_size else '✗':<10}")
            print(f"{'실제 데이터 길이':<20} {len(anih1_data):<30} {len(anih2_data):<30} {'✓' if len(anih1_data) == len(anih2_data) else '✗':<10}")
            
            # anih 필드 파싱
            min_size = min(len(anih1_data), len(anih2_data))
            fields1 = struct.unpack(f'<{min_size//4}I', anih1_data[:min_size])
            fields2 = struct.unpack(f'<{min_size//4}I', anih2_data[:min_size])
            
            field_names = ['cbSize', 'nFrames', 'nSteps', 'cx', 'cy', 'nBitCount', 'nPlanes', 'jifRate', 'flags']
            if len(fields1) > 9:
                field_names.append('sequence')
            
            print(f"\n{'필드':<20} {file1:<30} {file2:<30} {'일치?':<10}")
            for i, name in enumerate(field_names[:min(len(fields1), len(fields2))]):
                match = '✓' if fields1[i] == fields2[i] else '✗'
                if name == 'flags':
                    print(f"{name:<20} 0x{fields1[i]:08X} ({fields1[i]:<17}) 0x{fields2[i]:08X} ({fields2[i]:<17}) {match:<10}")
                else:
                    print(f"{name:<20} {fields1[i]:<30} {fields2[i]:<30} {match:<10}")
            
            # 추가 필드가 있는 경우
            if len(fields1) != len(fields2):
                print(f"\n⚠️  필드 개수 불일치: {len(fields1)} vs {len(fields2)}")
                if len(fields1) > len(fields2):
                    print(f"    {file1}에 추가 필드: {fields1[len(fields2):]}")
                else:
                    print(f"    {file2}에 추가 필드: {fields2[len(fields1):]}")
            
            # Hex dump 비교
            print(f"\n{'Hex (첫 48바이트)':<20}")
            print(f"  {file1}: {anih1_data[:48].hex()}")
            print(f"  {file2}: {anih2_data[:48].hex()}")
        
        # 다음 청크들 비교
        print("\n[3] 다음 청크들 비교")
        print("-" * 80)
        
        chunks1 = []
        chunks2 = []
        
        # file1의 나머지 청크들
        while True:
            chunk_id, size = read_chunk_header(f1)
            if chunk_id is None:
                break
            chunks1.append((chunk_id.decode() if chunk_id else 'N/A', size))
            f1.seek(size + (size % 2), 1)  # 데이터 + 패딩 건너뛰기
        
        # file2의 나머지 청크들
        while True:
            chunk_id, size = read_chunk_header(f2)
            if chunk_id is None:
                break
            chunks2.append((chunk_id.decode() if chunk_id else 'N/A', size))
            f2.seek(size + (size % 2), 1)  # 데이터 + 패딩 건너뛰기
        
        print(f"{'청크':<10} {file1 + ' (크기)':<35} {file2 + ' (크기)':<35}")
        max_chunks = max(len(chunks1), len(chunks2))
        for i in range(max_chunks):
            c1 = chunks1[i] if i < len(chunks1) else ('---', 0)
            c2 = chunks2[i] if i < len(chunks2) else ('---', 0)
            match = '✓' if c1 == c2 else '✗'
            print(f"[{i}] {c1[0]:<10} {c1[1]:<30} {c2[0]:<10} {c2[1]:<20} {match}")
        
        print("\n" + "=" * 80)
        print("비교 완료")
        print("=" * 80)


if __name__ == "__main__":
    compare_ani_files("image.ani", "image2.ani")
