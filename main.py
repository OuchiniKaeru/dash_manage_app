import json
import subprocess
import uuid
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, File, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
import ast
import re
import os
import atexit

app = FastAPI()

APPS_DIR = Path("apps")
CONFIG_FILE = Path("config.json")

APPS_DIR.mkdir(exist_ok=True)
if not CONFIG_FILE.exists():
    CONFIG_FILE.write_text(json.dumps({}))

# 起動中 Dash プロセス管理 (メモリ上のキャッシュ)
dash_processes = {}

# -----------------------------
# ヘルパー関数
# -----------------------------
def load_config():
    """設定ファイルを読み込む"""
    return json.loads(CONFIG_FILE.read_text(encoding="utf-8"))

def save_config(config):
    """設定ファイルを保存する"""
    CONFIG_FILE.write_text(json.dumps(config, indent=2, ensure_ascii=False))

def get_next_port():
    """次に利用可能なポート番号を取得する"""
    config = load_config()
    if not config:
        return 8050
    return max(info.get("port", 8049) for info in config.values()) + 1

# -----------------------------
# AST セキュリティチェック (変更なし)
# -----------------------------
FORBIDDEN_IMPORTS = {"os", "sys", "subprocess", "builtins"}
FORBIDDEN_CALLS = {"eval", "exec", "__import__"}

def validate_python_code(file_path):
    code = Path(file_path).read_text(encoding="utf-8")
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_IMPORTS:
                    raise ValueError(f"Forbidden import: {alias.name}")
        if isinstance(node, ast.ImportFrom):
            if node.module and node.module.split(".")[0] in FORBIDDEN_IMPORTS:
                raise ValueError(f"Forbidden import from: {node.module}")
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                raise ValueError(f"Forbidden call: {node.func.id}")

# -----------------------------
# プロセス管理 & 状態永続化
# -----------------------------
def start_dash_process(app_name: str):
    """Dashプロセスを開始し、状態を 'running' に更新する"""
    if app_name in dash_processes:
        return  # 既に起動中

    config = load_config()
    info = config.get(app_name)
    if not info:
        raise HTTPException(404, f"{app_name} not found")

    try:
        validate_python_code(info["file"])
    except Exception as e:
        raise HTTPException(400, f"ASTチェック失敗: {e}")

    proc = subprocess.Popen(["uv", "run", info["file"]])
    dash_processes[app_name] = proc
    
    # ステータスを更新して保存
    info['status'] = 'running'
    save_config(config)

def stop_dash_process(app_name: str, update_config: bool = True):
    """Dashプロセスを停止し、状態を 'stopped' に更新する"""
    proc = dash_processes.pop(app_name, None) # .popで辞書から削除
    if proc:
        proc.terminate()
        proc.wait()

    if update_config:
        config = load_config()
        if app_name in config:
            config[app_name]['status'] = 'stopped'
            save_config(config)

# -----------------------------
# サーバー起動時・終了時の処理
# -----------------------------
@app.on_event("startup")
def startup_event():
    """サーバー起動時に、'running' 状態のアプリをすべて再起動する"""
    config = load_config()
    for name, info in config.items():
        if info.get("status") == "running":
            # メモリ上のプロセス管理をリセット
            if name in dash_processes:
                stop_dash_process(name, update_config=False)
            print(f"Restarting app on startup: {name}")
            start_dash_process(name) # status更新もこの中で行われる

@atexit.register
def cleanup_processes():
    """サーバー終了時に、起動中の全プロセスを停止する"""
    print("Cleaning up running processes...")
    for name in list(dash_processes.keys()):
        stop_dash_process(name, update_config=False) # 終了時はconfigを更新しない

# -----------------------------
# 管理画面 UI
# -----------------------------
@app.get("/", response_class=HTMLResponse)
def index():
    config = load_config()
    
    table_rows = ""
    for name, info in config.items():
        # ステータス表示はconfig.jsonに完全準拠する
        status = info.get("status", "stopped")
        port = info.get("port", "N/A")
        
        start_stop_button = (
            f"<form action='/stop/{name}' method='post' style='display:inline;'><button type='submit'>Stop</button></form>"
            if status == "running"
            else f"<form action='/start/{name}' method='post' style='display:inline;'><button type='submit'>Start</button></form>"
        )

        view_button = (
            f"<form action='/view/{name}' method='get' style='display:inline;' target='_blank'><button type='submit'>View</button></form>"
             if status == "running"
             else f"<button type='submit' disabled>View</button>"
        )

        table_rows += f"""
        <tr>
            <td>{name}</td>
            <td>{port}</td>
            <td>{status}</td>
            <td>
                {view_button}
                {start_stop_button}
                <form action='/delete/{name}' method='post' style='display:inline;'>
                    <button type='submit' onclick="return confirm('本当に削除しますか？');">Delete</button>
                </form>
            </td>
        </tr>
        """

    html = f"""
    <!DOCTYPE html>
    <html lang="ja">
    <head>
        <meta charset="UTF-8">
        <title>Dash 管理UI</title>
        <style>
            body {{ font-family: sans-serif; }}
            table {{ border-collapse: collapse; width: 100%; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background-color: #f2f2f2; }}
            form {{ margin-bottom: 20px; }}
            button {{ cursor: pointer; }}
        </style>
    </head>
    <body>
        <h1>Dash 管理UI</h1>
        <table>
            <thead>
                <tr>
                    <th>アプリ名</th>
                    <th>ポート</th>
                    <th>ステータス</th>
                    <th>アクション</th>
                </tr>
            </thead>
            <tbody>
                {table_rows}
            </tbody>
        </table>
        <hr>
        <h2>Dashアプリアップロード</h2>
        <form action="/upload" enctype="multipart/form-data" method="post">
            <input type="file" name="file" accept=".py" required/>
            <input type="text" name="app_name" placeholder="アプリ名" required/>
            <button type="submit">Upload & Start</button>
        </form>
    </body>
    </html>
    """
    return HTMLResponse(content=html)

# -----------------------------
# Dash アップロード & ポート書き換え
# -----------------------------
@app.post("/upload")
async def upload(file: UploadFile = File(...), app_name: str = Form(...)):
    if not file.filename.endswith(".py"):
        raise HTTPException(400, "Pythonファイル(.py)をアップロードしてください")
    
    config = load_config()
    if app_name in config:
        raise HTTPException(400, f"アプリ名 '{app_name}' は既に使用されています。")

    save_path = APPS_DIR / f"{uuid.uuid4().hex}_{file.filename}"
    content = await file.read()
    
    try:
        temp_check_path = save_path.with_suffix(save_path.suffix + ".tmp")
        temp_check_path.write_bytes(content)
        validate_python_code(temp_check_path)
        temp_check_path.unlink()
    except Exception as e:
        raise HTTPException(400, f"ASTチェック失敗: {e}")

    new_port = get_next_port()
    code = content.decode("utf-8")
    
    def host_port_replacer(match):
        method_name, args_str = match.groups()
        cleaned_args_str = re.sub(r'\s+', ' ', args_str).strip()
        args_list = [arg.strip() for arg in cleaned_args_str.split(',')] if cleaned_args_str else []

        new_args_list = []
        port_found = False
        host_found = False

        for arg in args_list:
            if arg:
                if arg.startswith('port='):
                    new_args_list.append(f'port={new_port}')
                    port_found = True
                elif arg.startswith('host='):
                    new_args_list.append(arg) # 既存のhost指定を維持
                    host_found = True
                else:
                    new_args_list.append(arg)
        
        if not port_found:
            new_args_list.insert(0, f'port={new_port}')
        if not host_found:
            new_args_list.insert(0, 'host="0.0.0.0"')

        return f"{method_name}({', '.join(new_args_list)})"

    pattern = re.compile(r"(\.run(?:_server)?)\((.*?)\)", re.DOTALL)
    modified_code, n_replacements = pattern.subn(host_port_replacer, code, count=1)

    if n_replacements == 0:
        modified_code += f'\n\nif __name__ == "__main__":\n    app.run_server(port={new_port}, host="0.0.0.0")\n'

    save_path.write_text(modified_code, encoding="utf-8")

    # config.json に status='stopped' で初期登録
    config[app_name] = {"file": str(save_path), "port": new_port, "status": "stopped"}
    save_config(config)

    # Dash起動
    start_dash_process(app_name)

    return RedirectResponse("/", status_code=303)


# -----------------------------
# Dashプロセス操作エンドポイント
# -----------------------------
@app.post("/start/{app_name}")
def start_dash_endpoint(app_name: str):
    start_dash_process(app_name)
    return RedirectResponse("/", status_code=303)

@app.post("/stop/{app_name}")
def stop_dash_endpoint(app_name: str):
    stop_dash_process(app_name)
    return RedirectResponse("/", status_code=303)

@app.get("/view/{app_name}")
def view_dash(app_name: str):
    config = load_config()
    info = config.get(app_name)
    if not info:
        raise HTTPException(404, f"{app_name} not found")

    # configのstatusで判断
    if info.get("status") != "running":
        raise HTTPException(400, f"アプリ '{app_name}' は起動していません。Startボタンで起動してください。")

    port = info.get("port")
    if not port:
        raise HTTPException(500, "ポート番号が設定されていません。")
    
    return RedirectResponse(f"http://localhost:{port}")

@app.post("/delete/{app_name}")
def delete_dash(app_name: str):
    # メモリとconfigから情報を取得
    config = load_config()
    info = config.pop(app_name, None) # .popでconfigから削除
    if not info:
        raise HTTPException(404, f"{app_name} not found")

    # プロセスが実行中なら停止 (configは更新しない)
    stop_dash_process(app_name, update_config=False)

    # ファイルを削除
    try:
        file_path = Path(info["file"])
        if file_path.exists():
            os.remove(file_path)
    except OSError as e:
        print(f"Error deleting file {info['file']}: {e}")

    # 変更されたconfigを保存
    save_config(config)

    return RedirectResponse("/", status_code=303)
