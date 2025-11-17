"""
Flask-based universal document converter (single-file)
... (all your comments) ...
"""

import os
import tempfile
import subprocess
import zipfile
# --- MODIFIED LINE ---
from flask import Flask, request, send_file, jsonify, render_template
# ---------------------
from werkzeug.utils import secure_filename
import pypandoc
from pdf2docx import Converter as PDF2DOCXConverter
from pdfminer.high_level import extract_text
from PIL import Image
from pptx import Presentation
from pdf2image import convert_from_path


# -----------------------
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 200 * 1024 * 1024  # 200MB max (adjust)
try:
    from pdf2pptx import convert as pdf2pptx_convert
except ImportError:
    app.logger.warning("pdf2pptx not installed. PDF to PPTX conversion disabled.")
    pdf2pptx_convert = None
# Helpers
def pdf_to_pptx(input_path, output_path):
    """Converts PDF to PPTX using pdf2pptx."""
    if not pdf2pptx_convert:
        app.logger.error("pdf2pptx library is not available.")
        return None
    try:
        # This is the function from the library
        pdf2pptx_convert(input_path, output_path)
        
        if os.path.exists(output_path):
            return output_path
    except Exception as e:
        app.logger.warning('pdf_to_pptx conversion failed: %s', e)
    return None
def run_libreoffice_convert(input_path, out_dir, to_ext):
    """Use libreoffice headless to convert files. to_ext should be like 'pdf' or 'docx'."""
    try:
        # On Windows, this requires 'soffice.exe' to be in your system PATH
        cmd = [
            'soffice',
            '--headless',
            '--convert-to', to_ext,
            '--outdir', out_dir,
            input_path
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        base = os.path.splitext(os.path.basename(input_path))[0]
        out_path = os.path.join(out_dir, base + '.' + to_ext)
        if os.path.exists(out_path):
            return out_path
    except Exception as e:
        app.logger.warning('LibreOffice conversion failed: %s', e)
        # This is a common error if 'soffice' is not in the PATH
        app.logger.warning("Make sure LibreOffice is installed and 'soffice' is in your system PATH.")
    return None


def convert_docx_to_pdf(input_path, output_path):
    """Try docx2pdf (Windows) first, then LibreOffice."""
    try:
        from docx2pdf import convert as d2p
        # If output_path is a directory, docx2pdf will create it; we give exact file
        d2p(input_path, output_path)
        return output_path
    except Exception:
        # fallback to libreoffice
        out = run_libreoffice_convert(input_path, os.path.dirname(output_path), 'pdf')
        return out


def doc_to_docx(input_path, out_dir):
    # Use libreoffice to convert .doc -> .docx
    return run_libreoffice_convert(input_path, out_dir, 'docx')


def pdf_to_docx(input_path, output_path):
    try:
        cv = PDF2DOCXConverter(input_path)
        cv.convert(output_path, start=0, end=None)
        cv.close()
        return output_path
    except Exception as e:
        app.logger.warning('pdf2docx failed: %s', e)
        return None


def pdf_to_text(input_path):
    try:
        text = extract_text(input_path)
        return text
    except Exception as e:
        app.logger.warning('pdfminer extract_text failed: %s', e)
        return None


def txt_to_pdf(input_path, output_path):
    # Use pandoc to produce a clean PDF (requires pandoc + LaTeX or wkhtmltopdf)
    try:
        pypandoc.convert_file(input_path, 'pdf', outputfile=output_path)
        return output_path
    except Exception as e:
        app.logger.warning('pypandoc txt->pdf failed: %s', e)
        # fallback: simple image-based PDF using PIL (one page)
        try:
            with open(input_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
            # create a simple PDF by drawing text on an image — crude but works for short files
            img = Image.new('RGB', (2480, 3508), color=(255,255,255))
            from PIL import ImageDraw, ImageFont
            draw = ImageDraw.Draw(img)
            # default font
            y = 50
            for line in lines:
                draw.text((50, y), line.rstrip(), fill=(0,0,0))
                y += 20
                if y > 3400:
                    break
            img.save(output_path, 'PDF', resolution=100.0)
            return output_path
        except Exception as e2:
            app.logger.warning('Fallback txt->pdf failed: %s', e2)
    return None


def images_to_pdf(image_paths, output_path):
    imgs = []
    for p in image_paths:
        img = Image.open(p).convert('RGB')
        imgs.append(img)
    if imgs:
        imgs[0].save(output_path, save_all=True, append_images=imgs[1:])
        return output_path
    return None


def pdf_to_images(input_path, out_dir):
    try:
        # On Windows, this requires Poppler to be in your system PATH
        pages = convert_from_path(input_path)
        out_files = []
        for i, page in enumerate(pages):
            pth = os.path.join(out_dir, f'page_{i+1}.png')
            page.save(pth, 'PNG')
            out_files.append(pth)
        return out_files
    except Exception as e:
        app.logger.warning('pdf2image failed: %s', e)
        app.logger.warning("Make sure Poppler for Windows is installed and in your system PATH.")
        return []


def pptx_to_text(input_path):
    prs = Presentation(input_path)
    texts = []
    for slide in prs.slides:
        for shape in slide.shapes:
            if hasattr(shape, 'text'):
                texts.append(shape.text)
    return '\n\n'.join(texts)

# -----------------------------------------------
# NEW FUNCTION: Serve the HTML upload page
# -----------------------------------------------
@app.route('/')
def index():
    """Serves the main HTML page with the upload form."""
    try:
        # This tells Flask to look for 'index.html' 
        # in a folder named 'templates'
        return render_template('index.html')
    except Exception as e:
        # This helps debug if 'index.html' is missing or in the wrong place
        app.logger.error(f"Could not render index.html. Error: {e}")
        return "Error: Could not find 'index.html'. Make sure it's in a 'templates' folder.", 500
# -----------------------------------------------

@app.route('/convert', methods=['POST'])
def convert():
    if 'file' not in request.files:
        return jsonify({'error': 'no file uploaded'}), 400
    file = request.files['file']
    target = request.form.get('target', '').lower().strip()
    if file.filename == '':
        return jsonify({'error': 'empty filename'}), 400
    fname = secure_filename(file.filename)

    tmpdir = tempfile.mkdtemp()
    input_path = os.path.join(tmpdir, fname)
    file.save(input_path)

    name, ext = os.path.splitext(fname)
    ext = ext.lower().lstrip('.')

    # We'll route based on ext -> target
    try:
        if ext in ('docx',):
            if target == 'pdf':
                out = os.path.join(tmpdir, f'{name}.pdf')
                res = convert_docx_to_pdf(input_path, out)
                if res:
                    return send_file(res, as_attachment=True)
            if target == 'txt':
                out = os.path.join(tmpdir, f'{name}.txt')
                # use pypandoc
                pypandoc.convert_file(input_path, 'plain', outputfile=out)
                return send_file(out, as_attachment=True)
            if target == 'html':
                out = os.path.join(tmpdir, f'{name}.html')
                pypandoc.convert_file(input_path, 'html', outputfile=out)
                return send_file(out, as_attachment=True)

        if ext == 'doc':
            if target in ('docx',):
                res = doc_to_docx(input_path, tmpdir)
                if res:
                    return send_file(res, as_attachment=True)
            # You could add a doc -> pdf route here
            if target == 'pdf':
                # First convert doc -> docx
                docx_res = doc_to_docx(input_path, tmpdir)
                if docx_res:
                    # Then convert docx -> pdf
                    res = convert_docx_to_pdf(docx_res, os.path.join(tmpdir, f'{name}.pdf'))
                    if res:
                        return send_file(res, as_attachment=True)


        if ext == 'pdf':
            if target == 'docx':
                out = os.path.join(tmpdir, f'{name}.docx')
                res = pdf_to_docx(input_path, out)
                if res:
                    return send_file(res, as_attachment=True)
            if target == 'txt':
                text = pdf_to_text(input_path)
                out = os.path.join(tmpdir, f'{name}.txt')
                with open(out, 'w', encoding='utf-8') as f:
                    f.write(text or '')
                return send_file(out, as_attachment=True)
            if target == 'pptx':
                res = run_libreoffice_convert(input_path, tmpdir, 'pptx')
                if res:
                    return send_file(res, as_attachment=True)
            if target in ('images', 'pngs', 'images_zip'):
                imgs = pdf_to_images(input_path, tmpdir)
                if not imgs:
                    return jsonify({'error': 'failed to convert pdf to images'}), 500
                # zip them
                zip_path = os.path.join(tmpdir, f'{name}_pages.zip')
                with zipfile.ZipFile(zip_path, 'w') as z:
                    for p in imgs:
                        z.write(p, arcname=os.path.basename(p))
                return send_file(zip_path, as_attachment=True)

        if ext == 'txt':
            if target == 'pdf':
                out = os.path.join(tmpdir, f'{name}.pdf')
                res = txt_to_pdf(input_path, out)
                if res:
                    return send_file(res, as_attachment=True)
            if target == 'docx':
                out = os.path.join(tmpdir, f'{name}.docx')
                pypandoc.convert_file(input_path, 'docx', outputfile=out)
                return send_file(out, as_attachment=True)

        if ext == 'html':
            if target == 'pdf':
                out = os.path.join(tmpdir, f'{name}.pdf')
                # pandoc -> pdf (requires LaTeX or wkhtmltopdf)
                try:
                    pypandoc.convert_file(input_path, 'pdf', outputfile=out)
                    return send_file(out, as_attachment=True)
                except Exception:
                    # fallback to libreoffice
                    res = run_libreoffice_convert(input_path, tmpdir, 'pdf')
                    if res:
                        return send_file(res, as_attachment=True)

        if ext in ('pptx','ppt'):
            if target == 'pdf':
                # use libreoffice for reliable pptx->pdf
                res = run_libreoffice_convert(input_path, tmpdir, 'pdf')
                if res:
                    return send_file(res, as_attachment=True)
            if target == 'txt':
                text = pptx_to_text(input_path)
                out = os.path.join(tmpdir, f'{name}.txt')
                with open(out, 'w', encoding='utf-8') as f:
                    f.write(text)
                return send_file(out, as_attachment=True)

        if ext in ('epub',):
            if target == 'pdf':
                out = os.path.join(tmpdir, f'{name}.pdf')
                pypandoc.convert_file(input_path, 'pdf', outputfile=out)
                return send_file(out, as_attachment=True)

        if ext in ('md', 'markdown'):
            if target in ('pdf', 'docx', 'txt'):
                out_ext = target
                out = os.path.join(tmpdir, f'{name}.{out_ext}')
                pypandoc.convert_file(input_path, out_ext, outputfile=out)
                return send_file(out, as_attachment=True)

        if ext in ('jpg', 'jpeg', 'png'):
            if target == 'pdf':
                out = os.path.join(tmpdir, f'{name}.pdf')
                res = images_to_pdf([input_path], out)
                if res:
                    return send_file(res, as_attachment=True)

        # generic pandoc fallback: try to convert arbitrary->target
        if target in ('pdf','docx','html','txt'):
            try:
                out = os.path.join(tmpdir, f'{name}.{target}')
                pypandoc.convert_file(input_path, target, outputfile=out)
                return send_file(out, as_attachment=True)
            except Exception as e:
                app.logger.warning('Generic pandoc fallback failed: %s', e)

        return jsonify({'error': 'conversion not supported for this input/target combination'}), 400

    finally:
        # Note: we do not aggressively delete tmpdir immediately because send_file may still need it.
        # A real app would have a background cleanup job.
        pass


if __name__ == '__main__':
    app.run(debug=True, port=5000)