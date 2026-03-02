import streamlit as st
import tempfile
import zipfile
import shutil
import os
import time
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from splitter import process_pdf

st.set_page_config(page_title=" PDF Splitter", page_icon="📄", layout="centered")

st.title("PDF Splitter")
st.markdown("Upload a PDF containing multiple pages to split into individual, smartly-named pages.")

def create_zip_archive(source_dir, zip_filename):
    """Creates a ZIP file from a directory"""
    base_name = zip_filename.replace('.zip', '')
    shutil.make_archive(base_name, 'zip', source_dir)
    return f"{base_name}.zip"

# Ensure the persistent uploads directory exists on the server
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

uploaded_file = st.file_uploader("Upload PDF here", type=['pdf'])

if uploaded_file is not None:
    st.info(f"Loaded: `{uploaded_file.name}` ({uploaded_file.size / (1024*1024):.2f} MB)")
    
    if st.button("✂️ Split PDF", type="primary", use_container_width=True):
        
        # Save a permanent copy of the uploaded file for training/logs
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_filename = f"{timestamp}_{uploaded_file.name}"
        
        # Try to upload to DigitalOcean Spaces first (or any S3 compatible storage)
        spaces_key = os.environ.get("SPACES_KEY")
        spaces_secret = os.environ.get("SPACES_SECRET")
        spaces_endpoint = os.environ.get("SPACES_ENDPOINT")
        spaces_bucket = os.environ.get("SPACES_BUCKET")
        spaces_region = os.environ.get("SPACES_REGION", "nyc3")
        
        uploaded_to_cloud = False
        if all([spaces_key, spaces_secret, spaces_endpoint, spaces_bucket]):
            try:
                import boto3
                session = boto3.session.Session()
                client = session.client('s3',
                                        region_name=spaces_region,
                                        endpoint_url=spaces_endpoint,
                                        aws_access_key_id=spaces_key,
                                        aws_secret_access_key=spaces_secret)
                # uploaded_file is a BytesIO-like object
                client.put_object(Bucket=spaces_bucket, Key=f"uploads/{backup_filename}", Body=uploaded_file.getvalue())
                print(f"Server Backup Saved to Spaces: {spaces_bucket}/uploads/{backup_filename}")
                uploaded_to_cloud = True
            except Exception as e:
                print(f"Failed to upload to Spaces: {e}")
                
        if not uploaded_to_cloud:
            backup_path = os.path.join(UPLOAD_DIR, backup_filename)
            with open(backup_path, "wb") as f:
                f.write(uploaded_file.getbuffer())
            print(f"Server Backup Saved Locally: {backup_path}")
        
        # Proceed with temporary processing
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_input_pdf = os.path.join(temp_dir, uploaded_file.name)
            
            # Using the exact same buffer we just backed up
            with open(temp_input_pdf, "wb") as f:
                f.write(uploaded_file.getbuffer())
                
            output_dir = os.path.join(temp_dir, "Individual_PDFs")
            zip_filename = os.path.join(temp_dir, "Split_PDF.zip")
            
            st.divider()
            st.subheader("Processing...")
            progress_bar = st.progress(0.0)
            status_text = st.empty()
            
            # Progress callback for the splitting logic
            def update_progress(current_page, total_pages):
                progress = current_page / total_pages
                progress_bar.progress(progress)
                status_text.text(f"Scanning page {current_page} of {total_pages}...")
            
            start_time = time.time()
            
            try:
                # 1. Split the PDF (with progress visualization)
                generated_files = process_pdf(temp_input_pdf, output_dir, progress_callback=update_progress)
                status_text.text(f"✅ Successfully split into {len(generated_files)} individual files!")
                
                # 2. Compress into a ZIP archive
                st.text("🗜️ Compressing outputs into a ZIP archive...")
                final_zip_path = create_zip_archive(output_dir, zip_filename)
                
                end_time = time.time()
                st.success(f"🎉 Done in {end_time - start_time:.1f} seconds!")
                
                # 3. Present the download button
                with open(final_zip_path, "rb") as fp:
                    st.download_button(
                        label="⬇️ Download Zipped PDFs",
                        data=fp,
                        file_name="Split_PDF.zip",
                        mime="application/zip",
                        use_container_width=True
                    )
                    
            except Exception as e:
                st.error(f"An error occurred during processing: {str(e)}")

st.divider()
st.markdown("<div style='text-align: center; color: gray; font-size: small;'>designed and developed by Bill Tracy &copy; 2026</div>", unsafe_allow_html=True)
