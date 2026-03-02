import os
import re
import fitz  # PyMuPDF

def safe_filename(name):
    """Remove special characters from filename"""
    return re.sub(r'[\\/*?:"<>|]', "", name).strip()

def process_pdf(input_path, output_dir, progress_callback=None):
    """
    Splits a transcript PDF into individual deflated PDFs.
    
    Args:
        input_path (str): Path to the input PDF file.
        output_dir (str): Path to the directory where split PDFs will be saved.
        progress_callback (callable, optional): A function to call with progress updates.
                                                Signature: callback(current_page, total_pages)
    """
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"Error: Could not find {input_path}")

    os.makedirs(output_dir, exist_ok=True)
    
    doc = fitz.open(input_path)
    total_pages = len(doc)
    
    current_student_name = "Unknown"
    current_matric_no = "Unknown"
    
    start_page = 0
    generated_files = []
    
    for page_num in range(total_pages):
        page = doc[page_num]
        text = page.get_text()
        
        # We can identify a new transcript by checking for specific headers
        if "STUDENTS PERSONAL TRANSCRIPT" in text or "Matric. No:" in text:
            # Save the previous student's transcript if we have one
            # The previous student spans from start_page to page_num - 1
            if page_num > 0 and start_page < page_num:
                output_filename = f"{current_matric_no} - {current_student_name}.pdf"
                output_filename = safe_filename(output_filename)
                
                output_path = os.path.join(output_dir, output_filename)
                
                new_doc = fitz.open()
                new_doc.insert_pdf(doc, from_page=start_page, to_page=page_num - 1)
                new_doc.save(output_path, garbage=4, deflate=True)
                generated_files.append(output_path)
                
            # Start a new page range for the new student
            start_page = page_num
            
            # Try to extract the Matriculation Number
            matric_match = re.search(r'Matric\.?\s*No[:\s]+(\w+)', text, re.IGNORECASE)
            if matric_match:
                current_matric_no = matric_match.group(1).strip()
            else:
                current_matric_no = f"Unknown_Matric_{page_num}"
                
            # Try to extract Student Name
            name_match = re.search(r'Name[:\s]+(.*?)(?=\n|Course of Study|Faculty|Date of Birth)', text, re.IGNORECASE | re.DOTALL)
            if name_match:
                current_student_name = name_match.group(1).strip().replace('\n', ' ')
            else:
                current_student_name = f"Student_{page_num}"
                
        if progress_callback:
            progress_callback(page_num + 1, total_pages)
                
    # Save the last student's transcript
    if start_page < total_pages:
        output_filename = f"{current_matric_no} - {current_student_name}.pdf"
        output_filename = safe_filename(output_filename)
        output_path = os.path.join(output_dir, output_filename)
        
        new_doc = fitz.open()
        new_doc.insert_pdf(doc, from_page=start_page, to_page=total_pages - 1)
        new_doc.save(output_path, garbage=4, deflate=True)
        generated_files.append(output_path)
        
        if progress_callback:
            progress_callback(total_pages, total_pages)

    return generated_files
