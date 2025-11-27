import os
import socket
import uvicorn
import shutil
import mimetypes
from typing import List, Optional
from fastapi import FastAPI, UploadFile, File, Request, HTTPException, Form, Query
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
import qrcode
import io

# --- Configuration ---
UPLOAD_DIR = os.getcwd()  # Serve current directory by default
HOST = "0.0.0.0"
PORT = 8000

# File Classification Rules
CLASSIFICATION_RULES = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico"],
    "Videos": [".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm"],
    "Documents": [".pdf", ".doc", ".docx", ".txt", ".xls", ".xlsx", ".ppt", ".pptx", ".csv", ".md"],
    "Audio": [".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a"],
    "Archives": [".zip", ".rar", ".7z", ".tar", ".gz"],
    "Executables": [".exe", ".msi", ".bat", ".sh", ".py", ".js"],
}

app = FastAPI(title="Local File Share")

# --- CORS ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Frontend Template (Embedded) ---
HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Local File Share</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600&display=swap" rel="stylesheet">
    <style>
        body { font-family: 'Inter', sans-serif; }
        .drop-zone { transition: all 0.3s ease; }
        .drop-zone.dragover { border-color: #3b82f6; background-color: #eff6ff; }
    </style>
</head>
<body class="bg-gray-50 text-gray-800 min-h-screen">

    <div class="container mx-auto px-4 py-8 max-w-4xl">
        
        <!-- Header -->
        <header class="mb-8 text-center">
            <h1 class="text-3xl font-bold text-blue-600 mb-2">Local File Share</h1>
            <p class="text-gray-500">Fast & Secure LAN Sharing</p>
        </header>

        <!-- Upload Section -->
        <div id="drop-zone" class="bg-white p-8 rounded-xl shadow-sm border-2 border-dashed border-gray-300 mb-8 drop-zone text-center cursor-pointer">
            <div class="space-y-4">
                <svg class="mx-auto h-12 w-12 text-gray-400" stroke="currentColor" fill="none" viewBox="0 0 48 48" aria-hidden="true">
                    <path d="M28 8H12a4 4 0 00-4 4v20m32-12v8m0 0v8a4 4 0 01-4 4H12a4 4 0 01-4-4v-4m32-4l-3.172-3.172a4 4 0 00-5.656 0L28 28M8 32l9.172-9.172a4 4 0 015.656 0L28 28m0 0l4 4m4-24h8m-4-4v8m-12 4h.02" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
                </svg>
                <div class="text-gray-600">
                    <span class="font-medium text-blue-600 hover:text-blue-500">Click to upload</span> or drag and drop
                </div>
                <p class="text-xs text-gray-500">Files will be automatically sorted into folders</p>
            </div>
            <input id="file-upload" type="file" class="hidden" multiple>
        </div>

        <!-- Progress Bar -->
        <div id="progress-container" class="hidden mb-8">
            <div class="flex justify-between mb-1">
                <span class="text-sm font-medium text-blue-700">Uploading...</span>
                <span id="progress-text" class="text-sm font-medium text-blue-700">0%</span>
            </div>
            <div class="w-full bg-gray-200 rounded-full h-2.5">
                <div id="progress-bar" class="bg-blue-600 h-2.5 rounded-full" style="width: 0%"></div>
            </div>
        </div>

        <!-- Breadcrumbs & Navigation -->
        <div class="flex items-center justify-between mb-4">
            <nav class="flex" aria-label="Breadcrumb">
                <ol class="inline-flex items-center space-x-1 md:space-x-3">
                    <li class="inline-flex items-center">
                        <a href="/" class="inline-flex items-center text-sm font-medium text-gray-700 hover:text-blue-600">
                            <svg class="w-4 h-4 mr-2" fill="currentColor" viewBox="0 0 20 20"><path d="M10.707 2.293a1 1 0 00-1.414 0l-7 7a1 1 0 001.414 1.414L4 10.414V17a1 1 0 001 1h2a1 1 0 001-1v-2a1 1 0 011-1h2a1 1 0 011 1v2a1 1 0 001 1h2a1 1 0 001-1v-6.586l.293.293a1 1 0 001.414-1.414l-7-7z"></path></svg>
                            Home
                        </a>
                    </li>
                    {% if current_path %}
                    <li>
                        <div class="flex items-center">
                            <svg class="w-6 h-6 text-gray-400" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M7.293 14.707a1 1 0 010-1.414L10.586 10 7.293 6.707a1 1 0 011.414-1.414l4 4a1 1 0 010 1.414l-4 4a1 1 0 01-1.414 0z" clip-rule="evenodd"></path></svg>
                            <span class="ml-1 text-sm font-medium text-gray-500 md:ml-2">{{ current_path }}</span>
                        </div>
                    </li>
                    {% endif %}
                </ol>
            </nav>
            {% if current_path %}
            <a href="{{ parent_link }}" class="text-sm text-blue-600 hover:underline flex items-center">
                <svg class="w-4 h-4 mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10 19l-7-7m0 0l7-7m-7 7h18"></path></svg>
                Back
            </a>
            {% endif %}
        </div>

        <!-- File List -->
        <div class="bg-white shadow-sm rounded-xl overflow-hidden">
            <div class="px-6 py-4 border-b border-gray-100 bg-gray-50 flex justify-between items-center">
                <h2 class="font-semibold text-gray-700">Contents</h2>
                <button onclick="location.reload()" class="text-sm text-blue-600 hover:underline">Refresh</button>
            </div>
            <ul class="divide-y divide-gray-100" id="file-list">
                <!-- Folders -->
                {% for folder in folders %}
                <li class="hover:bg-gray-50 transition duration-150">
                    <a href="/?path={{ folder.path }}" class="block px-6 py-4 flex items-center group">
                        <div class="flex-shrink-0 mr-4">
                            <svg class="h-8 w-8 text-yellow-400" fill="currentColor" viewBox="0 0 20 20">
                                <path d="M2 6a2 2 0 012-2h5l2 2h5a2 2 0 012 2v6a2 2 0 01-2 2H4a2 2 0 01-2-2V6z"></path>
                            </svg>
                        </div>
                        <div class="flex-1 min-w-0">
                            <p class="text-sm font-medium text-gray-900 truncate">{{ folder.name }}</p>
                            <p class="text-xs text-gray-500">Folder</p>
                        </div>
                        <div class="ml-4 flex-shrink-0">
                            <svg class="h-5 w-5 text-gray-400 group-hover:text-blue-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" />
                            </svg>
                        </div>
                    </a>
                </li>
                {% endfor %}

                <!-- Files -->
                {% for file in files %}
                <li class="hover:bg-gray-50 transition duration-150">
                    <a href="/download/{{ file.path }}" class="block px-6 py-4 flex items-center group">
                        <div class="flex-shrink-0 mr-4">
                            <svg class="h-6 w-6 text-gray-400 group-hover:text-blue-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z" />
                            </svg>
                        </div>
                        <div class="flex-1 min-w-0">
                            <p class="text-sm font-medium text-gray-900 truncate">{{ file.name }}</p>
                            <p class="text-xs text-gray-500">{{ file.size }}</p>
                        </div>
                        <div class="ml-4 flex-shrink-0">
                            <svg class="h-5 w-5 text-gray-400 group-hover:text-blue-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                            </svg>
                        </div>
                    </a>
                </li>
                {% endfor %}

                {% if not files and not folders %}
                <li class="px-6 py-8 text-center text-gray-500 text-sm">
                    Empty directory.
                </li>
                {% endif %}
            </ul>
        </div>
    </div>

    <script>
        const dropZone = document.getElementById('drop-zone');
        const fileInput = document.getElementById('file-upload');
        const progressContainer = document.getElementById('progress-container');
        const progressBar = document.getElementById('progress-bar');
        const progressText = document.getElementById('progress-text');

        // Drag & Drop Events
        ['dragenter', 'dragover', 'dragleave', 'drop'].forEach(eventName => {
            dropZone.addEventListener(eventName, preventDefaults, false);
        });

        function preventDefaults(e) {
            e.preventDefault();
            e.stopPropagation();
        }

        ['dragenter', 'dragover'].forEach(eventName => {
            dropZone.addEventListener(eventName, () => dropZone.classList.add('dragover'), false);
        });

        ['dragleave', 'drop'].forEach(eventName => {
            dropZone.addEventListener(eventName, () => dropZone.classList.remove('dragover'), false);
        });

        dropZone.addEventListener('drop', handleDrop, false);
        dropZone.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', (e) => handleFiles(e.target.files));

        function handleDrop(e) {
            const dt = e.dataTransfer;
            const files = dt.files;
            handleFiles(files);
        }

        function handleFiles(files) {
            if (files.length === 0) return;
            uploadFiles(files);
        }

        function uploadFiles(files) {
            const formData = new FormData();
            for (let i = 0; i < files.length; i++) {
                formData.append('files', files[i]);
            }

            progressContainer.classList.remove('hidden');
            
            const xhr = new XMLHttpRequest();
            xhr.open('POST', '/upload', true);

            xhr.upload.onprogress = function(e) {
                if (e.lengthComputable) {
                    const percentComplete = (e.loaded / e.total) * 100;
                    progressBar.style.width = percentComplete + '%';
                    progressText.innerText = Math.round(percentComplete) + '%';
                }
            };

            xhr.onload = function() {
                if (xhr.status === 200) {
                    window.location.reload();
                } else {
                    alert('Error uploading files');
                }
                progressContainer.classList.add('hidden');
            };

            xhr.send(formData);
        }
    </script>
</body>
</html>
"""

# --- Utils ---
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"

def format_size(size):
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size < 1024.0:
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} PB"

def print_qr(url):
    qr = qrcode.QRCode()
    qr.add_data(url)
    qr.make(fit=True)
    print("\nScan this QR code to connect:\n")
    qr.print_ascii(invert=True)
    print(f"\nServer running at: {url}\n")

def get_category(filename):
    ext = os.path.splitext(filename)[1].lower()
    for category, extensions in CLASSIFICATION_RULES.items():
        if ext in extensions:
            return category
    return "Others"

# --- Routes ---
@app.get("/", response_class=HTMLResponse)
async def list_files(request: Request, path: str = Query("", description="Relative path to list")):
    # Security check: prevent traversing up
    if ".." in path or path.startswith("/") or path.startswith("\\"):
        path = ""
    
    target_dir = os.path.join(UPLOAD_DIR, path)
    
    if not os.path.exists(target_dir) or not os.path.isdir(target_dir):
        target_dir = UPLOAD_DIR
        path = ""

    files = []
    folders = []
    
    try:
        with os.scandir(target_dir) as entries:
            for entry in entries:
                if entry.name.startswith('.'):
                    continue
                
                rel_path = os.path.join(path, entry.name).replace("\\", "/")
                
                if entry.is_dir():
                    folders.append({
                        "name": entry.name,
                        "path": rel_path
                    })
                elif entry.is_file():
                    files.append({
                        "name": entry.name,
                        "path": rel_path,
                        "size": format_size(entry.stat().st_size)
                    })
    except Exception as e:
        print(f"Error reading directory: {e}")
    
    # Sort folders and files
    folders.sort(key=lambda x: x['name'].lower())
    files.sort(key=lambda x: x['name'].lower())

    # Calculate parent link
    parent_link = "/"
    if path:
        parent_path = os.path.dirname(path)
        if parent_path:
            parent_link = f"/?path={parent_path.replace(os.sep, '/')}"
    
    from jinja2 import Template
    template = Template(HTML_TEMPLATE)
    return template.render(
        files=files, 
        folders=folders, 
        current_path=path, 
        parent_link=parent_link
    )

@app.post("/upload")
async def upload_files(files: List[UploadFile] = File(...)):
    for file in files:
        category = get_category(file.filename)
        target_folder = os.path.join(UPLOAD_DIR, category)
        
        if not os.path.exists(target_folder):
            os.makedirs(target_folder)
            
        file_path = os.path.join(target_folder, file.filename)
        
        # Handle duplicates
        base, ext = os.path.splitext(file.filename)
        counter = 1
        while os.path.exists(file_path):
            file_path = os.path.join(target_folder, f"{base}({counter}){ext}")
            counter += 1
            
        try:
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Could not save file: {e}")
            
    return {"message": "Files uploaded successfully"}

@app.get("/download/{path:path}")
async def download_file(path: str):
    # Security check
    if ".." in path:
        raise HTTPException(status_code=400, detail="Invalid path")
        
    file_path = os.path.join(UPLOAD_DIR, path)
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(path=file_path, filename=os.path.basename(file_path))
    raise HTTPException(status_code=404, detail="File not found")

if __name__ == "__main__":
    local_ip = get_local_ip()
    url = f"http://{local_ip}:{PORT}"
    
    print_qr(url)
    
    uvicorn.run(app, host=HOST, port=PORT, log_level="info")
