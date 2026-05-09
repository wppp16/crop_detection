from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import User
from django.http import HttpResponse
from django.core.files.base import ContentFile
from django.db.models import Count
from django.db.models.functions import TruncDate
from .models import DetectionRecord
from .forms import CustomUserChangeForm, ProfileForm
from .utils import run_detection, call_ai, generate_pdf
import json
import os
from datetime import timedelta, datetime, time      # ← 关键行
from django.utils import timezone                  # ← 关键行
from collections import Counter

from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login as auth_login

from django.contrib import messages
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth import update_session_auth_hash

from .utils import CLASS_ZH_MAP, get_chinese_name
from django.conf import settings

def is_admin(user): 
    return user.is_authenticated and user.is_staff


@login_required
def index(request):
    # ========== 近七天检测次数 ==========
    today = timezone.localdate()
    week_ago = today - timedelta(days=6)
    tz = timezone.get_current_timezone()
    week_start = timezone.make_aware(datetime.combine(week_ago, time.min), tz)
    week_end = timezone.make_aware(datetime.combine(today, time.max), tz)

    records_7d = DetectionRecord.objects.filter(created_at__range=(week_start, week_end))
    date_counts = Counter()
    for r in records_7d:
        local_date = timezone.localtime(r.created_at).date()
        date_counts[local_date] += 1

    dates_list = [week_ago + timedelta(days=i) for i in range(7)]
    dates_labels = [d.strftime('%m-%d') for d in dates_list]
    counts_7d = [date_counts.get(d, 0) for d in dates_list]

    # ========== 八种类别统计（固定中文顺序，只统计八类） ==========
    # 使用 utils 中定义的固定中文列表
    from .utils import FIXED_CLASSES_ZH, get_chinese_name
    class_total_fixed = {cls: 0 for cls in FIXED_CLASSES_ZH}

    all_records = DetectionRecord.objects.all()
    for record in all_records:
        if record.detection_data:
            for det in record.detection_data.get('detections', []):
                eng_name = det.get('class', '')
                zh_name = get_chinese_name(eng_name)
                # 只统计属于预定义八类的检测结果
                if zh_name in class_total_fixed:
                    class_total_fixed[zh_name] += 1
                # 不属于八类的忽略（不再动态添加）

    # ========== 实时预测信息（最近10条） ==========
    recent_records = DetectionRecord.objects.order_by('-created_at')[:10]
    recent_list = []
    for rec in recent_records:
        recent_list.append({
            'username': rec.user.username,
            'model_file': rec.model_file or 'N/A',
            'threshold': rec.confidence_threshold,
            'ai_model': rec.ai_model_used or '不使用AI',
            'time': timezone.localtime(rec.created_at).strftime('%Y-%m-%d %H:%M:%S'),
        })

    context = {
        'daily_dates': json.dumps(dates_labels),
        'daily_counts': json.dumps(counts_7d),
        'class_totals': json.dumps(class_total_fixed),
        'recent_records': recent_list,
    }
    return render(request, 'detection/index.html', context)

@login_required
def detect(request):
    if request.method == 'POST':
        image = request.FILES.get('image')
        ai_choice = request.POST.get('ai_choice', 'none')
        use_ai = ai_choice != 'none'
        model_choice = ai_choice if use_ai else ''

        if not image:
            return render(request, 'detection/detect.html', {'error': '请上传图片'})

        record = DetectionRecord(user=request.user)
        record.original_image.save(image.name, image, save=False)

        # ---------- 新增：记录模型和阈值 ----------
        # 从配置提取模型文件名
        record.model_file = os.path.basename(settings.YOLO_MODEL_PATH)
        threshold = float(request.POST.get('threshold', 0.65))
        record.confidence_threshold = threshold
        
        # -------------------------------------
        img_io, det_data = run_detection(record.original_image.path, conf=threshold)
        record.detection_data = det_data
        record.result_image.save(f"result_{image.name}", ContentFile(img_io.getvalue()), save=False)
        record.save()

        if use_ai:
            prompt = f"检测到以下作物目标：{json.dumps(det_data['detections'], ensure_ascii=False)}，请给出种植管理建议。"
            suggestion = call_ai(prompt, model_choice)
            record.ai_suggestion = suggestion
            record.ai_model_used = model_choice
            record.save()

        return redirect('detection:result', pk=record.pk)

    return render(request, 'detection/detect.html')

@login_required
def result(request, pk):
    record = get_object_or_404(DetectionRecord, pk=pk, user=request.user)
    # 转换检测数据中的类别为中文
    if record.detection_data:
        for det in record.detection_data.get('detections', []):
            det['class'] = get_chinese_name(det.get('class', ''))
    return render(request, 'detection/result.html', {'record': record})

@login_required
def export_pdf(request, pk):
    record = get_object_or_404(DetectionRecord, pk=pk, user=request.user)
    pdf_buffer = generate_pdf(record)
    response = HttpResponse(pdf_buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="report_{record.pk}.pdf"'
    return response

@user_passes_test(is_admin)
def user_manage(request):
    users = User.objects.all()
    return render(request, 'detection/user_manage.html', {'users': users})

@user_passes_test(is_admin)
def user_edit(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        form = CustomUserChangeForm(request.POST, instance=user)
        if form.is_valid():
            user = form.save(commit=False)
            # 根据 is_staff 复选框同步设置管理员权限
            user.is_staff = form.cleaned_data['is_staff']
            user.is_superuser = form.cleaned_data['is_staff']
            user.save()
            return redirect('detection:user_manage')
    else:
        form = CustomUserChangeForm(instance=user, initial={'is_staff': user.is_staff})
    return render(request, 'detection/user_edit.html', {'form': form, 'edit_user': user})

@login_required
def profile(request):
    if request.method == 'POST':
        form = ProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            return redirect('detection:profile')
    else:
        form = ProfileForm(instance=request.user)

    admin_users = User.objects.filter(is_staff=True)
    context = {
        'form': form,
        'admin_users': admin_users,
    }
    return render(request, 'detection/profile.html', context)

@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            # 保持用户登录状态（密码修改后会话不会失效）
            update_session_auth_hash(request, user)
            messages.success(request, '密码修改成功，请使用新密码登录。')
            return redirect('detection:profile')
        else:
            messages.error(request, '请更正以下错误。')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'detection/change_password.html', {'form': form})

def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()          # 保存用户，默认 is_staff=False
            username = form.cleaned_data.get('username')
            messages.success(request, f'账号 {username} 创建成功，请登录')
            return redirect('login')    # 跳转到登录页
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

from django.contrib.auth.forms import SetPasswordForm

@user_passes_test(is_admin)
def user_reset_password(request, user_id):
    user = get_object_or_404(User, pk=user_id)
    if request.method == 'POST':
        form = SetPasswordForm(user, request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, f'用户 {user.username} 的密码已重置')
            return redirect('detection:user_manage')
    else:
        form = SetPasswordForm(user)
    return render(request, 'detection/user_reset_password.html', {
        'form': form,
        'edit_user': user
    })