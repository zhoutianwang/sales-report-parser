import json
import os
import time
import pandas as pd
from datetime import datetime
from typing import List, Dict, Any, Optional

from minimax_langchain import ocr_recognize, simple_chat_with_json

IMAGE_FIELDS = [
    "日期",
    "总销售",
    "产品净销售",
    "现烤面包",
    "袋装面包",
    "软点",
    "西点",
    "中点",
    "蛋糕个数",
    "蛋糕金额",
    "卡劵",
    "交易次数"
]


def get_all_images() -> List[str]:
    image_extensions = ['.jpg', '.jpeg', '.png', '.bmp']
    image_files = []
    for file in os.listdir(os.getcwd()):
        ext = os.path.splitext(file)[1].lower()
        if ext in image_extensions:
            image_files.append(file)
    return sorted(image_files)


def extract_data_with_retry(
    image_path: str,
    image_file: str,
    max_retries: int = 3
) -> Optional[List[Dict[str, Any]]]:
    for attempt in range(max_retries):
        try:
            print(f"  第 {attempt + 1} 次尝试提取: {image_file}")

            print(f"  正在进行OCR识别...")
            text_lines = ocr_recognize(image_path)

            if not text_lines:
                print(f"  × OCR未能识别出任何文字")
            else:
                ocr_text = "\n".join(text_lines)
                print(f"  OCR识别完成，文字行数: {len(text_lines)}")

                prompt = f"""请从以下OCR识别的销售报表文本中提取数据。

OCR识别结果：
{ocr_text}

请严格按照以下JSON格式输出一个数组，不要添加任何其他内容：
[
  {{"日期": "", "总销售": "", "产品净销售": "", "现烤面包": "", "袋装面包": "", "软点": "", "西点": "", "中点": "", "蛋糕个数": "", "蛋糕金额": "", "卡劵": "", "交易次数": ""}}
]

注意：
1. 日期格式请提取为 YYYY-MM-DD 格式
2. OCR识别可能存在误差，请根据上下文合理推断和修正数据
3. 图片中的所有数据必须完整准确提取，不能遗漏任何一个字段
4. 如果某个字段在文本中找不到，请填写"无"
5. 如果文本只包含1天的数据，就只返回1个对象"""

                result = simple_chat_with_json(prompt)

                if result and isinstance(result, list) and len(result) > 0:
                    print(f"  ✓ 成功提取 {len(result)} 条数据")
                    return result
                elif result and isinstance(result, dict) and "error" not in result:
                    return [result]

            print(f"  × 第 {attempt + 1} 次尝试未获取到有效数据")

        except Exception as e:
            print(f"  × 第 {attempt + 1} 次尝试出错: {str(e)}")

        if attempt < max_retries - 1:
            print(f"  等待 2 秒后重试...")
            time.sleep(2)

    print(f"  ✗ {image_file} 经过 {max_retries} 次尝试后仍然失败")
    return None


def parse_date(date_str: str) -> datetime:
    if not date_str or date_str == "无":
        return datetime.min

    for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y年%m月%d日", "%m/%d", "%d"]:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return datetime.min


def save_to_json(data: List[Dict[str, Any]], filename: str = "output.json"):
    with open(filename, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"已保存 JSON 文件: {filename}")


def convert_to_excel(data: List[Dict[str, Any]], filename: str = "output.xlsx"):
    if not data:
        print("没有数据可转换")
        return

    df = pd.DataFrame(data)

    df['日期_排序'] = df['日期'].apply(parse_date)
    df = df.sort_values('日期_排序')
    df = df.drop(columns=['日期_排序'])

    columns_order = IMAGE_FIELDS
    available_columns = [col for col in columns_order if col in df.columns]
    df = df[available_columns]

    df_transposed = df.set_index('日期').T

    df_transposed.to_excel(filename)
    print(f"已保存 Excel 文件: {filename}")

    print("\n=== Excel 预览 ===")
    print(df_transposed.to_string())


def main():
    print("=" * 60)
    print("开始批量处理图片")
    print("=" * 60)

    image_files = get_all_images()
    print(f"\n找到 {len(image_files)} 张图片: {image_files}")

    all_data = []

    for image_file in image_files:
        image_path = os.path.join(os.getcwd(), image_file)
        print(f"\n{'='*40}")
        print(f"正在处理: {image_file}")
        print(f"{'='*40}")

        data_list = extract_data_with_retry(image_path, image_file)
        if data_list:
            all_data.extend(data_list)
            print(f"✓ {image_file} 提取成功，共 {len(data_list)} 条")
        else:
            print(f"✗ {image_file} 提取失败")

    print(f"\n{'='*60}")
    print(f"共提取 {len(all_data)} 条数据")
    print(f"{'='*60}")

    if len(all_data) > 0:
        save_to_json(all_data)
        convert_to_excel(all_data)
    else:
        print("没有提取到数据")


if __name__ == "__main__":
    main()
