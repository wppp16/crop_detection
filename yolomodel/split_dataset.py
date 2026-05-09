import os
import shutil
import random

# ===================== 固定路径（不用改！）=====================
IMAGE_DIR = r"D:\project\bishe\dataset\images"  # 图片
LABEL_DIR = r"D:\project\bishe\dataset\labels"  # 标签
OUTPUT_DIR = r"D:\project\bishe\dataset_split"  # 输出
# ==============================================================

TRAIN_RATIO = 0.8
VAL_RATIO = 0.1
TEST_RATIO = 0.1

# 创建输出文件夹结构
for folder in ["train/images", "train/labels",
               "val/images", "val/labels",
               "test/images", "test/labels"]:
    os.makedirs(os.path.join(OUTPUT_DIR, folder), exist_ok=True)

# 获取所有图片文件名
all_images = [f for f in os.listdir(IMAGE_DIR) if f.endswith(('.jpg', '.png', '.jpeg'))]
random.seed(42)
random.shuffle(all_images)

total = len(all_images)
train_num = int(total * TRAIN_RATIO)
val_num = int(total * VAL_RATIO)

train_files = all_images[:train_num]
val_files = all_images[train_num:train_num+val_num]
test_files = all_images[train_num+val_num:]

def copy_files(files, split):
    for img_name in files:
        # 复制图片
        img_src = os.path.join(IMAGE_DIR, img_name)
        img_dst = os.path.join(OUTPUT_DIR, split, "images", img_name)
        shutil.copy(img_src, img_dst)

        # 复制对应的标签
        label_name = os.path.splitext(img_name)[0] + ".txt"
        label_src = os.path.join(LABEL_DIR, label_name)
        label_dst = os.path.join(OUTPUT_DIR, split, "labels", label_name)
        if os.path.exists(label_src):
            shutil.copy(label_src, label_dst)

copy_files(train_files, "train")
copy_files(val_files, "val")
copy_files(test_files, "test")

# 生成 data.yaml
yaml_content = """train: ../train/images
val: ../val/images
test: ../test/images

nc: 8
names:
  0: Cassava bacteria blight
  1: Cassava brown spot
  2: Cassava green mite
  3: Maize streak virus
  4: Maize grasshoper
  5: Maize leaf beetle
  6: Maize leaf blight
  7: Tomato leaf blight
"""

with open(os.path.join(OUTPUT_DIR, "data.yaml"), "w", encoding="utf-8") as f:
    f.write(yaml_content)

print(f"✅ 划分完成！")
print(f"总图片：{total}")
print(f"训练集：{len(train_files)}")
print(f"验证集：{len(val_files)}")
print(f"测试集：{len(test_files)}")
print(f"输出目录：{OUTPUT_DIR}")