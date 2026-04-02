# Environment Setup

```bash
mkdir -p ./api_lid
tar -xzf api_lid.tar.gz -C ./api_lid
source ./api_lid/bin/activate
conda-unpack
```

---

# Usage

## Start the Server

```bash
uvicorn api_endpoint:app --host 0.0.0.0 --port 8000
```

## Send a Request

```bash
curl -X POST "http://localhost:8000/detect" \
-F "files=@/path/to/local/file1.mp3" \
-F "files=@/path/to/local/file2.mp3"
```

---

# Notes

1. Please replace the file paths with the actual local paths on your system (please ensure not to remove the @, the filepath should follow the @ symbol).

