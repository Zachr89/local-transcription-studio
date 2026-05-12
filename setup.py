"""Setup script for local-transcription-studio."""

from setuptools import setup, find_packages

setup(
    name="local-transcription-studio",
    version="0.1.0",
    packages=find_packages(),
    include_package_data=True,
    package_data={
        "local_transcription_studio": [
            "templates/*.html",
            "static/*"
        ]
    },
    install_requires=[
        "fastapi>=0.109.0",
        "uvicorn[standard]>=0.27.0",
        "openai-whisper>=20231117",
        "torch>=2.1.0",
        "torchaudio>=2.1.0",
        "pyannote.audio>=3.1.1",
        "pydub>=0.25.1",
        "python-multipart>=0.0.6",
        "jinja2>=3.1.3",
        "aiofiles>=23.2.1",
        "stripe>=8.0.0",
        "python-dotenv>=1.0.0"
    ],
    entry_points={
        "console_scripts": [
            "transcription-studio=local_transcription_studio.main:run"
        ]
    },
    python_requires=">=3.10"
)
