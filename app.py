import os
from flask import Flask, request, send_file, render_template
import pypandoc
from pdf2image import convert_from_path
from PIL import Image
from moviepy.editor import AudioFileClip, VideoFileClip

app = Flask(__name__)

UPLOAD_FOLDER = "uploads"
CONVERTED_FOLDER = "converted"

os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(CONVERTED_FOLDER, exist_ok=True)


@app.route('/')
def index():
    return render_template("index.html")


@app.route('/convert', methods=['POST'])
def convert():
    file = request.files['file']
    output_format = request.form["target_format"]


    # Save input file
    input_path = os.path.join(UPLOAD_FOLDER, file.filename)
    file.save(input_path)

    filename, ext = os.path.splitext(file.filename)
    ext = ext.lower()
    output_path = os.path.join(CONVERTED_FOLDER, f"{filename}.{output_format}")

    try:

        # ---------------------------------------------------------
        # 1. IMAGE → PDF
        # ---------------------------------------------------------
        if ext in [".jpg", ".jpeg", ".png"] and output_format == "pdf":
            img = Image.open(input_path)
            img.convert("RGB").save(output_path)
            return send_file(output_path, as_attachment=True)

        # ---------------------------------------------------------
        # 2. PDF → IMAGES
        # ---------------------------------------------------------
        if ext == ".pdf" and output_format in ["jpg", "png"]:
            pages = convert_from_path(input_path)
            image_path = os.path.join(CONVERTED_FOLDER, f"{filename}.{output_format}")
            pages[0].save(image_path, output_format.upper())
            return send_file(image_path, as_attachment=True)

        # ---------------------------------------------------------
        # 3. AUDIO → AUDIO (mp3, wav)
        # ---------------------------------------------------------
        if ext in [".mp3", ".wav", ".aac"] and output_format in ["mp3", "wav"]:
            audio = AudioFileClip(input_path)
            audio.write_audiofile(output_path)
            return send_file(output_path, as_attachment=True)

        # ---------------------------------------------------------
        # 4. VIDEO → VIDEO (mp4, avi, gif)
        # ---------------------------------------------------------
        if ext in [".mp4", ".avi", ".mkv"] and output_format in ["mp4", "avi", "gif"]:
            video = VideoFileClip(input_path)
            video.write_videofile(output_path)
            return send_file(output_path, as_attachment=True)

        # ---------------------------------------------------------
        # 5. FIX txt conversion (Pandoc uses "plain")
        # ---------------------------------------------------------
        pandoc_format = output_format
        if output_format == "txt":
            pandoc_format = "plain"

        # ---------------------------------------------------------
        # 6. PDF conversions require PDF engine
        # ---------------------------------------------------------
        if output_format == "pdf":
            pypandoc.convert_file(
                input_path,
                "pdf",
                outputfile=output_path,
                extra_args=['--pdf-engine=wkhtmltopdf']
            )
        else:
            # Regular document conversions (doc/docx/html/md etc.)
            pypandoc.convert_file(
                input_path,
                pandoc_format,
                outputfile=output_path
            )

        return send_file(output_path, as_attachment=True)

    except Exception as e:
        return f"❌ Conversion failed: {e}"


if __name__ == "__main__":
    app.run(debug=True)
