ROAD HAZARD SAFETY SYSTEM - MOBILE/DESKTOP COMPATIBILITY PATCH

WHAT THIS PATCH CHANGES
- Adds separate Take Photo (rear camera hint) and Gallery/Files upload controls.
- Uses one shared selected-photo flow so either camera or file picker reaches AI scan and report submission.
- Adds responsive touch-friendly upload controls for phones/tablets.
- Improves GPS fallback: high-accuracy request, then one network-assisted retry.
- Keeps manual map/search/latitude-longitude location fallback.
- Adds HEIC/HEIF image support and converts those uploads to JPEG before YOLO/OpenCV analysis.
- Does not include or overwrite your trained model weights or database.

APPLY ON MAC
1. Keep the existing project folder: ~/Desktop/Road Hazard Safety System 3.0
2. Put this ZIP in ~/Downloads.
3. In Terminal run:

cd "$HOME/Desktop/Road Hazard Safety System 3.0" &&
cp main.py main.py.before_mobile_patch &&
cp app/config.py app/config.py.before_mobile_patch &&
cp app/static/index.html app/static/index.html.before_mobile_patch &&
cp app/static/js/app.js app/static/js/app.js.before_mobile_patch &&
cp app/static/css/styles.css app/static/css/styles.css.before_mobile_patch &&
cp requirements.txt requirements.txt.before_mobile_patch &&
unzip -o "$HOME/Downloads/RoadHazard_Mobile_Compatibility_Patch.zip" -d . &&
source .venv/bin/activate &&
pip install -r requirements.txt

4. Start the app:
python3 main.py

IMPORTANT MOBILE GPS/CAMERA NOTE
- Automatic GPS requires a secure browser context (HTTPS), except localhost.
- A phone opening http://<Mac-LAN-IP>:8000 is not a secure context, so GPS can be blocked even though the laptop works.
- For Android/iPhone testing, deploy the app behind HTTPS (for example, your HTTPS Render deployment). Then grant browser Camera/Location permissions.
- If GPS is denied or unavailable, use the map/search or enter latitude and longitude manually.
- Browser/device permissions and GPS hardware vary; no web app can force permission or guarantee a GPS fix indoors.

VALIDATION
- Frontend JavaScript passed `node --check`.
- Python files passed `py_compile`.
