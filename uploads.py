"""사용자가 업로드하는 상품 이미지를 안전하게 처리한다 (spec §7.2).

여기서 지키는 규칙:
- 클라이언트가 보낸 파일명/확장자를 그대로 신뢰하지 않는다
- 서버측에서 랜덤 파일명을 생성한다
- 확장자 화이트리스트 + 실제 파일 내용(매직 바이트)을 검사한다
- templates 디렉터리가 아닌 static/uploads에 저장해 static으로 서빙한다
"""
import os
import uuid

from security import ValidationError

# 허용하는 이미지 포맷의 매직 바이트 시그니처. 확장자만이 아니라 실제 바이트를
# 검사해야 ".png"로 위장한 실행파일/스크립트 업로드를 막을 수 있다.
_SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": "png",
    b"\xff\xd8\xff": "jpg",
    b"GIF87a": "gif",
    b"GIF89a": "gif",
}


def _sniff_extension(header):
    for sig, ext in _SIGNATURES.items():
        if header.startswith(sig):
            return ext
    # WEBP: RIFF....WEBP
    if header[0:4] == b"RIFF" and header[8:12] == b"WEBP":
        return "webp"
    return None


def save_product_image(file_storage, upload_folder):
    """업로드된 이미지를 검증하고 저장한다. 파일이 없으면 None을 반환하고,
    저장에 성공하면 (안전하고 랜덤한) 저장 파일명을 반환한다.
    안전하지 않거나 형식이 잘못된 경우 ValidationError를 발생시킨다.
    """
    if file_storage is None or file_storage.filename == "":
        return None

    header = file_storage.stream.read(16)
    file_storage.stream.seek(0)
    ext = _sniff_extension(header)
    if ext is None:
        raise ValidationError("Unsupported or invalid image file.")

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size > 5 * 1024 * 1024:
        raise ValidationError("Image must be 5 MB or smaller.")

    os.makedirs(upload_folder, exist_ok=True)
    filename = f"{uuid.uuid4().hex}.{ext}"
    dest = os.path.join(upload_folder, filename)
    file_storage.save(dest)
    return filename
