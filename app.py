"""
DonJuan Flask Application
Dungeon generator web interface
"""
import secrets
from pathlib import Path

from flask import Flask, render_template, send_from_directory

# Create Flask app
app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(16)
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max upload

# Ensure temp directory exists
TEMP_DIR = Path(__file__).parent / 'static' / 'temp'
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Register API blueprint
from api.routes import api_bp
app.register_blueprint(api_bp, url_prefix='/api')


def _render_index():
    """Render the generator page with the texture packs the renderer supports."""
    from donjuan.dungeon.renderer import PACK_NAMES

    pack_labels = {
        "stone": "Камень",
        "cave": "Пещера",
        "wood": "Дерево",
        "sandstone": "Песчаник",
    }
    return render_template(
        'index.html',
        packs=PACK_NAMES,
        pack_labels=pack_labels,
    )


@app.route('/')
def index():
    """Main page with generation controls"""
    return _render_index()


@app.route('/result/<session_id>')
def result(session_id):
    """Result page showing generated dungeon"""
    return render_template('result.html', session_id=session_id)


@app.route('/static/temp/<path:filename>')
def serve_temp_file(filename):
    """Serve temporary generated images"""
    return send_from_directory(TEMP_DIR, filename)


@app.errorhandler(404)
def not_found(e):
    return _render_index(), 404


@app.errorhandler(500)
def server_error(e):
    return {'error': 'Internal server error', 'message': str(e)}, 500


# Cleanup old temp files on startup
def cleanup_old_files():
    """Remove temp files older than 1 hour"""
    import time
    now = time.time()
    cutoff = now - 3600  # 1 hour
    
    for file in TEMP_DIR.glob('*'):
        if file.is_file() and file.stat().st_mtime < cutoff:
            try:
                file.unlink()
            except Exception:
                pass


if __name__ == '__main__':
    cleanup_old_files()
    app.run(host='0.0.0.0', port=5000, debug=True)
