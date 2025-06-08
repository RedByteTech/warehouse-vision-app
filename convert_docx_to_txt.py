# convert_docx_to_txt.py
import sys
from docx import Document


def convert(input_path, output_path):
    # Load the DOCX file
    doc = Document(input_path)
    # Extract text from each paragraph
    text = [para.text for para in doc.paragraphs]
    # Write the extracted text to the output file
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(text))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        print("Usage: python convert_docx_to_txt.py <input_docx> <output_txt>")
        sys.exit(1)
    input_docx = sys.argv[1]
    output_txt = sys.argv[2]
    convert(input_docx, output_txt) 