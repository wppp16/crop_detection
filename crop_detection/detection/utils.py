import json
from io import BytesIO
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from django.conf import settings
from openai import OpenAI
from ultralytics import YOLO
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from django.utils import timezone
import os
_model = None

# 八种病虫害中英文映射（键使用小写，方便匹配）
CLASS_ZH_MAP = {
    'cassava bacteria blight': '木薯细菌性枯萎病',
    'cassava brown spot': '木薯褐斑病',
    'cassava green mite': '木薯绿螨',
    'maize streak virus': '玉米条纹病毒病',
    'maize grasshoper': '蝗虫',
    'maize leaf beetle': '叶甲',
    'maize leaf blight': '玉米叶枯病',
    'tomato leaf blight': '番茄叶枯病',
}
# 统一小写和去除首尾空格
CLASS_ZH_MAP = {k.lower().strip(): v for k, v in CLASS_ZH_MAP.items()}

# 固定顺序（用于首页图表）
FIXED_CLASSES_ZH = [
    '木薯细菌性枯萎病',
    '木薯褐斑病',
    '木薯绿螨',
    '玉米条纹病毒病',
    '蝗虫',
    '叶甲',
    '玉米叶枯病',
    '番茄叶枯病',
]

def get_chinese_name(eng_name):
    """英文类别 → 中文，未匹配则返回原值"""
    return CLASS_ZH_MAP.get(eng_name.lower().strip(), eng_name)


def get_yolo_model():
    global _model
    if _model is None:
        _model = YOLO(settings.YOLO_MODEL_PATH)
    return _model

def run_detection(image_path, conf=0.65):
    model = get_yolo_model()
    results = model(image_path, conf=conf)
    # ... 其余不变
    result = results[0]

    classes = result.names
    boxes = result.boxes
    detections = []
    if boxes is not None:
        for box in boxes:
            cls_id = int(box.cls[0])
            detections.append({
                'class': classes[cls_id],
                'confidence': float(box.conf[0]),
                'bbox': box.xyxy.tolist()[0]
            })

    result_img = Image.fromarray(result.plot()[..., ::-1])
    img_io = BytesIO()
    result_img.save(img_io, format='JPEG')
    img_io.seek(0)

    return img_io, {
        'total_objects': len(detections),
        'detections': detections,
        'class_names': list(classes.values())
    }

def call_ai(prompt, model_choice='deepseek'):
    try:
        if model_choice == 'deepseek':
            api_key = settings.DEEPSEEK_API_KEY
            base_url = settings.DEEPSEEK_BASE_URL
            model_name = 'deepseek-chat'
        else:  # qwen
            api_key = settings.QWEN_API_KEY
            base_url = settings.QWEN_BASE_URL
            model_name = 'qwen-plus'

        client = OpenAI(api_key=api_key, base_url=base_url)
        response = client.chat.completions.create(
            model=model_name,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "你是一位经验丰富的农业专家"
                        "你会根据作物检测结果给出实用的种植管理建议。"
                        "回答时请注意："
                        "- 使用纯文本，不要出现 Markdown 表格（如 | 符号制表）,不要出现*，不要超过800字；"
                        "- 可以用自然段落表述，适当使用小标题来区分不同方面；"
                        "- 关键信息可以使用数字序号（1. 2. 3.）或破折号引导，但整体语气保持流畅。"
                    )
                },
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            temperature=0.7,
            max_tokens=600     # 稍微放宽，允许更完整的解释
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"[AI建议暂时不可用] 错误：{str(e)}"

def generate_pdf(record):
    # ---------- 注册中文字体 ----------
    font_paths = [
        'C:/Windows/Fonts/simhei.ttf',      # Windows 黑体
        'C:/Windows/Fonts/msyh.ttc',        # 微软雅黑
        '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
        '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
    ]
    local_font = os.path.join(os.path.dirname(__file__), 'simhei.ttf')
    font_paths.append(local_font)

    cjk_font = 'Helvetica'
    for fpath in font_paths:
        if os.path.exists(fpath):
            pdfmetrics.registerFont(TTFont('ChineseFont', fpath))
            cjk_font = 'ChineseFont'
            break

    # ---------- 自动换行与自动分页辅助函数 ----------
    def draw_wrapped_text(p, text, x, y, max_width, font_name, font_size, line_spacing):
        """
        绘制自动换行文本，自动分页，返回最后所在页的 y 坐标
        """
        # 将文本按段落拆分
        paragraphs = text.split('\n')
        lines = []
        for para in paragraphs:
            if para == '':
                lines.append('')
                continue
            # 按宽度分行
            current_line = ''
            for char in para:
                test_line = current_line + char
                w = pdfmetrics.stringWidth(test_line, font_name, font_size)
                if w <= max_width:
                    current_line = test_line
                else:
                    lines.append(current_line)
                    current_line = char
            if current_line:
                lines.append(current_line)

        bottom_margin = 50
        for line in lines:
            if y < bottom_margin:
                p.showPage()
                p.setFont(font_name, font_size)
                y = A4[1] - 50
            p.drawString(x, y, line)
            y -= line_spacing
        return y

    # ---------- 开始创建 PDF ----------
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    left_margin = 50
    right_margin = 50
    usable_width = width - left_margin - right_margin
    y = height - 50          # 起始纵坐标

    # 1. 标题（居中）
    p.setFont(cjk_font, 20)
    title = "作物检测报告"
    title_width = pdfmetrics.stringWidth(title, cjk_font, 20)
    p.drawString((width - title_width) / 2, y, title)
    y -= 40

    # 2. 用户和时间
    p.setFont(cjk_font, 12)
    p.drawString(left_margin, y, f"用户: {record.user.username}")
    y -= 20
    local_time = timezone.localtime(record.created_at)  # 转换为本地时间
    p.drawString(left_margin, y, f"时间: {local_time.strftime('%Y-%m-%d %H:%M')}")
    y -= 30

    # 3. 检测结果统计
    data = record.detection_data
    if data:
        p.drawString(left_margin, y, f"检测到目标总数: {data.get('total_objects', 0)}")
        y -= 20
        class_count = {}
        # 在 generate_pdf 函数中，class_count 部分
        for d in data['detections']:
            zh_name = get_chinese_name(d['class'])
            class_count[zh_name] = class_count.get(zh_name, 0) + 1
        for cls, count in class_count.items():
            p.drawString(left_margin + 20, y, f"- {cls}: {count} 个")
            y -= 20
        y -= 10

    # 4. 图片（原图和结果图，紧接上方内容）
    has_original = bool(record.original_image)
    has_result = bool(record.result_image)
    img_area_top_y = y          # 图片区域起始 y
    img_height = 160            # 统一图片高度
    img_spacing = 20

    if has_original or has_result:
        # 检查空间，若不够则先分页
        if y - img_height < 50:
            p.showPage()
            y = height - 50
            img_area_top_y = y

        # 绘制原图（左边）
        if has_original:
            try:
                img = ImageReader(record.original_image.path)
                p.drawImage(img, left_margin, y - img_height,
                            width=220, height=img_height, preserveAspectRatio=True)
            except:
                pass
        # 绘制结果图（右边）
        if has_result:
            try:
                img = ImageReader(record.result_image.path)
                p.drawImage(img, left_margin + 220 + img_spacing, y - img_height,
                            width=220, height=img_height, preserveAspectRatio=True)
            except:
                pass
        # 更新 y 到图片下方
        y = y - img_height - 15

    # 5. AI 建议（自动换行 + 自动分页）
    if record.ai_suggestion:
        # 留出空间写 "AI 建议:" 标题
        if y < 80:
            p.showPage()
            y = height - 50
        p.setFont(cjk_font, 10)
        p.drawString(left_margin, y, "AI 建议:")
        y -= 18
        # 绘制正文，自动换行分页
        draw_wrapped_text(p, record.ai_suggestion, left_margin + 10, y,
                          usable_width - 10, cjk_font, 10, 15)

    p.showPage()
    p.save()
    buffer.seek(0)
    return buffer