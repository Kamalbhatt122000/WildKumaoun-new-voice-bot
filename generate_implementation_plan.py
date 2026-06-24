from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
OUTPUT_DOCX = ROOT / "WildKumaon_Voice_Bot_Implementation_Plan.docx"
OUTPUT_PNG = ROOT / "wildkumaon_architecture_diagram.png"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def setup_document(document):
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)

    for section in document.sections:
        section.top_margin = Inches(0.7)
        section.bottom_margin = Inches(0.7)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)


def add_title(document):
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("WildKumaon Voice Bot\nImplementation Plan")
    r.bold = True
    r.font.size = Pt(22)
    r.font.color.rgb = RGBColor(34, 58, 102)

    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("LiveKit + Python + Firebase + React")
    r.italic = True
    r.font.size = Pt(11)


def add_heading(document, text, level=1):
    p = document.add_paragraph()
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(15 if level == 1 else 12.5)
    r.font.color.rgb = RGBColor(34, 58, 102)


def add_bullets(document, items):
    for item in items:
        document.add_paragraph(item, style="List Bullet")


def add_numbered(document, items):
    for item in items:
        document.add_paragraph(item, style="List Number")


def add_table(document, headers, rows):
    table = document.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = table.rows[0].cells
    for idx, header in enumerate(headers):
        hdr[idx].text = header
        set_cell_shading(hdr[idx], "D9E8FB")
    for row_data in rows:
        row = table.add_row().cells
        for idx, value in enumerate(row_data):
            row[idx].text = value
    return table


def create_architecture_diagram(output_path: Path):
    width, height = 1500, 900
    image = Image.new("RGB", (width, height), "#F6F8FC")
    draw = ImageDraw.Draw(image)

    try:
        title_font = ImageFont.truetype("arialbd.ttf", 30)
        box_title_font = ImageFont.truetype("arialbd.ttf", 20)
        text_font = ImageFont.truetype("arial.ttf", 17)
        small_font = ImageFont.truetype("arial.ttf", 15)
    except OSError:
        title_font = ImageFont.load_default()
        box_title_font = ImageFont.load_default()
        text_font = ImageFont.load_default()
        small_font = ImageFont.load_default()

    def box(x1, y1, x2, y2, title, lines, fill):
        draw.rounded_rectangle((x1, y1, x2, y2), radius=24, fill=fill, outline="#33558C", width=3)
        draw.text((x1 + 18, y1 + 14), title, font=box_title_font, fill="#1E2E4D")
        y = y1 + 52
        for line in lines:
            draw.text((x1 + 18, y), f"- {line}", font=text_font, fill="#233654")
            y += 28

    def arrow(x1, y1, x2, y2, label):
        draw.line((x1, y1, x2, y2), fill="#5178B8", width=5)
        if abs(x2 - x1) >= abs(y2 - y1):
            draw.polygon([(x2, y2), (x2 - 18, y2 - 10), (x2 - 18, y2 + 10)], fill="#5178B8")
        else:
            draw.polygon([(x2, y2), (x2 - 10, y2 - 18), (x2 + 10, y2 - 18)], fill="#5178B8")
        mx = (x1 + x2) / 2
        my = (y1 + y2) / 2
        draw.rounded_rectangle((mx - 65, my - 18, mx + 65, my + 18), radius=8, fill="#FFFFFF", outline="#B8C6DE")
        bbox = draw.textbbox((0, 0), label, font=small_font)
        tw = bbox[2] - bbox[0]
        th = bbox[3] - bbox[1]
        draw.text((mx - tw / 2, my - th / 2), label, font=small_font, fill="#33558C")

    draw.text((420, 32), "WildKumaon Voice Bot Architecture", font=title_font, fill="#223A66")

    box(
        70, 170, 350, 340,
        "Guest Call",
        [
            "Guest calls from room extension",
            "Query is spoken naturally",
            "Call is routed into LiveKit",
        ],
        "#DCEBFA",
    )
    box(
        430, 120, 1060, 410,
        "LiveKit Voice Bot",
        [
            "Plays fixed welcome message",
            "Listens to guest request",
            "Uses .env for model and provider settings",
            "Extracts request details into structured data",
            "Calls backend API to save task in Firebase",
            "Transfers immediately for human or emergency",
        ],
        "#E6F4EA",
    )
    box(
        1160, 170, 1420, 340,
        "Hotel Staff",
        [
            "Front desk",
            "Housekeeping",
            "Maintenance",
        ],
        "#FFF1D8",
    )
    box(
        150, 520, 560, 760,
        "Python Backend",
        [
            "FastAPI endpoints for task create/update",
            "Validation and room mapping",
            "Firebase integration",
            "No secrets hardcoded",
        ],
        "#FBE3E6",
    )
    box(
        640, 520, 940, 760,
        "Firebase",
        [
            "Firestore stores requests",
            "Realtime data for UI",
            "Optional auth later",
        ],
        "#FFF8CF",
    )
    box(
        1020, 520, 1370, 760,
        "React Dashboard",
        [
            "Shows incoming requests",
            "Displays room, issue, urgency",
            "Lets staff update status",
        ],
        "#EAE2F8",
    )

    arrow(350, 255, 430, 255, "voice")
    arrow(745, 410, 745, 520, "API")
    arrow(560, 640, 640, 640, "write")
    arrow(940, 640, 1020, 640, "realtime")
    arrow(1060, 255, 1160, 255, "transfer")

    draw.text(
        (120, 820),
        "All configurable values such as API keys, model name, Firebase settings, LiveKit settings, and app URLs must come from .env files.",
        font=small_font,
        fill="#384B70",
    )

    image.save(output_path)


def build_document():
    document = Document()
    setup_document(document)
    add_title(document)

    add_heading(document, "1. Goal")
    document.add_paragraph(
        "I am building a simple hotel voice bot for WildKumaon using LiveKit, a Python backend, Firebase, and a React dashboard. "
        "The bot will answer guest room calls, understand the guest request, and save the request in Firebase so hotel staff can see it in the React app."
    )

    add_heading(document, "2. What This Bot Should Do")
    add_bullets(document, [
        "Answer the call with: 'Namaste, this is WildKumaon guest assistant. This call may be recorded for service quality. How may I help you?'",
        "Listen to the guest request and respond clearly and briefly.",
        "Handle requests such as water, towels, room cleaning, food or tea, Wi-Fi help, heater or AC or electricity issue, bathroom issue, checkout timing, local guidance, and transfer requests.",
        "If the request is simple, confirm it and create a task.",
        "If the request is unclear, ask one short clarification.",
        "If the guest asks for a human, transfer immediately.",
        "If the guest mentions an emergency, transfer immediately and mark the request as urgent.",
    ])

    add_heading(document, "3. Data To Capture")
    add_bullets(document, [
        "Caller extension",
        "Mapped room number",
        "Guest request summary",
        "Department",
        "Item or issue",
        "Quantity if available",
        "Urgency",
        "Preferred time if mentioned",
        "Language used",
        "Whether human transfer was requested",
    ])

    add_heading(document, "4. Configuration Rule")
    document.add_paragraph(
        "No credentials or provider values will be hardcoded. Every configurable value must come from environment files so that it can be changed later without changing the application code."
    )
    add_table(document, ["Use .env for", "Examples"], [
        ("LiveKit", "LIVEKIT_URL, LIVEKIT_API_KEY, LIVEKIT_API_SECRET"),
        ("LLM / voice model", "MODEL_PROVIDER, MODEL_NAME, STT_PROVIDER, STT_MODEL, TTS_PROVIDER, TTS_MODEL"),
        ("Firebase", "FIREBASE_PROJECT_ID, FIREBASE_CLIENT_EMAIL, FIREBASE_PRIVATE_KEY, FIREBASE_STORAGE_BUCKET"),
        ("Backend", "API_HOST, API_PORT, LOG_LEVEL, CORS_ORIGIN"),
        ("Frontend", "VITE_API_BASE_URL, VITE_FIREBASE_* values"),
    ])

    add_heading(document, "5. Simple Architecture")
    document.add_paragraph(
        "The bot will stay simple: LiveKit handles the voice conversation, the Python backend receives the structured request and writes it to Firebase, and the React app reads those requests and shows them to staff."
    )
    document.add_picture(str(OUTPUT_PNG), width=Inches(9.4))
    cap = document.add_paragraph("Figure 1. Simple implementation architecture.")
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.runs[0].italic = True

    add_heading(document, "6. Implementation Structure")
    for line in [
        "backend/",
        "backend/app/main.py",
        "backend/app/config.py",
        "backend/app/routes/requests.py",
        "backend/app/services/livekit_handler.py",
        "backend/app/services/request_parser.py",
        "backend/app/services/firebase_service.py",
        "backend/app/models/request.py",
        "backend/.env",
        "frontend/",
        "frontend/src/App.tsx",
        "frontend/src/pages/Dashboard.tsx",
        "frontend/src/components/RequestTable.tsx",
        "frontend/src/services/firebase.ts",
        "frontend/src/services/api.ts",
        "frontend/.env",
    ]:
        document.add_paragraph(line, style="Intense Quote")

    add_heading(document, "7. Backend Plan")
    add_numbered(document, [
        "Create a FastAPI project for the backend.",
        "Create a config module that reads all settings from .env.",
        "Create a request schema for the captured fields.",
        "Add a route that receives the confirmed request from the LiveKit bot.",
        "Map caller extension to room number before saving the task.",
        "Validate required fields and assign default values when needed.",
        "Save the request into Firestore with status set to 'open'.",
        "Add a simple route to list requests if the frontend needs backend-driven reads later.",
    ])

    add_heading(document, "8. LiveKit Bot Plan")
    add_numbered(document, [
        "Set up the LiveKit voice agent entry point.",
        "Load LiveKit credentials and model/provider settings from .env.",
        "Use the exact welcome message at the start of every call.",
        "Keep the prompt limited to hotel guest support only.",
        "Extract the guest request into structured fields after understanding the query.",
        "If the request is simple, confirm it and call the backend API.",
        "If the request is unclear, ask one short clarification only.",
        "If the guest asks for a human or the request is an emergency, trigger transfer immediately.",
    ])

    add_heading(document, "9. Firebase Plan")
    add_numbered(document, [
        "Create a Firestore collection named 'requests'.",
        "Store one document per guest request.",
        "Use fields for extension, room number, request summary, department, item or issue, quantity, urgency, preferred time, language, transfer flag, status, and created time.",
        "Use server timestamps for created_at and updated_at.",
        "Keep Firebase credentials outside the code and load them from environment configuration.",
    ])

    add_heading(document, "10. React App Plan")
    add_numbered(document, [
        "Create a simple React dashboard.",
        "Connect the app to Firebase using environment variables only.",
        "Read the requests collection in real time.",
        "Show a clean table or cards for incoming requests.",
        "Display room number, request, department, urgency, preferred time, status, and created time.",
        "Add simple status actions such as Open, In Progress, and Completed.",
    ])

    add_heading(document, "11. Request Document Shape")
    add_table(document, ["Field", "Purpose"], [
        ("caller_extension", "Extension from which the guest called"),
        ("room_number", "Mapped hotel room number"),
        ("request_summary", "Short summary of what the guest needs"),
        ("department", "Housekeeping, front desk, kitchen, maintenance, etc."),
        ("item_or_issue", "Requested item or reported issue"),
        ("quantity", "Count if applicable"),
        ("urgency", "normal or urgent"),
        ("preferred_time", "Guest preferred service time if mentioned"),
        ("language_used", "Language used during the call"),
        ("human_transfer_requested", "true or false"),
        ("status", "open, in_progress, completed"),
    ])

    add_heading(document, "12. Important Rules While Implementing")
    add_bullets(document, [
        "Do not hardcode API keys, secrets, Firebase values, provider names, or model names.",
        "Do not ask the guest unnecessary questions.",
        "Do not collect payment card details, OTP, PIN, or sensitive identity information.",
        "Keep the conversation short and operational.",
        "Save every confirmed request in Firebase so the React app can show it immediately.",
    ])

    add_heading(document, "13. Build Order")
    add_numbered(document, [
        "Set up backend and frontend projects.",
        "Add .env based configuration to both projects.",
        "Create Firebase project and Firestore collection structure.",
        "Build the FastAPI endpoint for creating requests.",
        "Build the LiveKit voice bot and connect it to the backend endpoint.",
        "Build the React dashboard and connect it to Firebase.",
        "Test full flow: guest speaks -> bot understands -> request saved -> request visible in dashboard.",
    ])

    document.save(OUTPUT_DOCX)


if __name__ == "__main__":
    create_architecture_diagram(OUTPUT_PNG)
    build_document()
    print(f"Created: {OUTPUT_DOCX}")
    print(f"Created: {OUTPUT_PNG}")
