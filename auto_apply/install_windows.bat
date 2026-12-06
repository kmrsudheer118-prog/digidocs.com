@echo off
REM Okkasari run cheyyandi (malli run chesina parledhu)
cd /d "%~dp0"
REM OpenCV 5 lo face detection ledu -> anni OpenCV versions teesi 4.x vestundi
python -m pip uninstall -y opencv-python opencv-contrib-python opencv-python-headless opencv-contrib-python-headless
python -m pip install -r requirements.txt
python -m playwright install chromium
python -c "import cv2; print('OpenCV', cv2.__version__, 'OK' if hasattr(cv2, 'CascadeClassifier') else 'PROBLEM')"
echo.
echo Install ayyindi. Ippudu start_watch.bat double-click cheyyandi.
pause
