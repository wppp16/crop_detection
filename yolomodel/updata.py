import os

# 你的标签文件夹
label_dir = r"D:\project\bishe\dataset\labels"

for filename in os.listdir(label_dir):
    # ======================
    # 跳过 classes.txt
    # ======================
    if filename == "classes.txt":
        continue

    if filename.endswith(".txt"):
        file_path = os.path.join(label_dir, filename)
        
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        new_lines = []
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            parts = line.split()
            if not parts:
                continue
            
            # 只处理数字开头的正常标签行
            if not parts[0].isdigit():
                continue
            
            # ======================
            # 修改在这里：≥7 才减 1
            # ======================
            cls_id = int(parts[0])
            if cls_id >= 7:
                cls_id -= 1
            
            parts[0] = str(cls_id)
            new_lines.append(" ".join(parts))
        
        # 写回文件
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(new_lines))

print("✅ 处理完成！仅对 ≥7 的标签减1，已跳过 classes.txt！")