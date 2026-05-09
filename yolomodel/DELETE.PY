import os

# 你的标签文件夹路径
label_folder = r"D:\project\毕设\image-01\Tomato leaf blight-8\label"
# 你的图片文件夹（和label同级）
img_folder = r"D:\project\毕设\image-01\Tomato leaf blight-8"

# 1. 获取所有图片的文件名（不带后缀）
img_names = set()
for filename in os.listdir(img_folder):
    if filename.lower().endswith((".jpg", ".jpeg", ".png", ".bmp")):
        name = os.path.splitext(filename)[0]
        img_names.add(name)

# 2. 遍历标签，删除没有对应图片的txt
delete_count = 0
for filename in os.listdir(label_folder):
    if filename.endswith(".txt"):
        # 获取标签文件名（不带后缀）
        txt_name = os.path.splitext(filename)[0]
        # 如果图片里没有这个名字，就删除txt
        if txt_name not in img_names:
            txt_path = os.path.join(label_folder, filename)
            os.remove(txt_path)
            delete_count += 1
            print(f"已删除多余标签：{filename}")

print(f"\n✅ 清理完成！共删除 {delete_count} 个多余标签文件")