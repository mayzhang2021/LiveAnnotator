import streamlit as st
from streamlit_pdf_viewer import pdf_viewer
from streamlit_modal import Modal
from tkinter import filedialog
import LiveAnnotator as LA
import PDFviewer
import PMFtoLookup
import threading
import queue
import os
import time
import re
from pdf2image import convert_from_path
from config import settings
from PIL import Image
import requests
import io
import fitz
import webbrowser
import threading
import time
#from streamlit_ace import st_ace
sysdebug = True
last = False
#output = ""
messages = []
last_modified_time = 0

# Initialize session state
if 'output' not in st.session_state:
    st.session_state.output = ""
if 'autorefresh' not in st.session_state:
    st.session_state.autorefresh = False
if 'last_modified_time' not in st.session_state:
    st.session_state.last_modified_time = 0
    
def print_to_console(message, console_output, clear=False):
    if clear:
        st.session_state.output = ""
    st.session_state.output += message + "\n"
    # with console_output.container():
    #     st.code(st.session_state.output, language=None, height=50)
    with console_output.container():
        if "Parsing through documents" in message:
            st.code(message, language=None, height=70)
        if "Building instrument status summary..." in message:
            st.code(message, language=None, height=70)
        if "Annotating PDF, please wait..." in message:
            st.code(message, language=None, height=70)
        if "Finished!" in message:
            st.code(message, language=None, height=70)

def show_pdf_page(pdf_file, page_number):
    # Open the PDF file
    pdf_viewer(
        pdf_file,
        width=700,
        height=700,
        zoom_level=0.5,                    # 120% zoom
        viewer_align="center",             # Center alignment
        show_page_separator=True,           # Show separators between pages
        pages_to_render=[page_number]
    )
    # doc = fitz.open(pdf_file)

    # # Render the first page as an image
    # page = doc.load_page(page_number)
    # pix = page.get_pixmap()
    # output = pix.tobytes("png")

    # # Display the image
    # st.image(output)

import urllib.parse

def create_diagnostic_mailto():
    # Collect diagnostic info
    diagnostic_info = f"""Hi,

I'm having an issue with Live Annotator. Here are my current settings:

STIM file: {getattr(settings, 'stimgen_file_path', 'Not selected')}
PDF file: {getattr(settings, 'sch_file_path', 'Not selected')}
Pages: {getattr(settings, 'pages', 'Not specified')}
Site: {getattr(settings, 'site1', 'Not specified')}
Display ranges: {getattr(settings, 'display_ranges', False)}
Display connections: {getattr(settings, 'display_connections', False)}
Alias enable: {getattr(settings, 'alias_enable', False)}

Issue description:
[Please describe your issue here]

Steps to reproduce:
1. 
2. 
3. 

Expected behavior:
[What did you expect to happen?]
"""
    
    subject = "Live Annotator - Issue Report"
    mailto_url = f"mailto:your-email@example.com?subject={urllib.parse.quote(subject)}&body={urllib.parse.quote(diagnostic_info)}"
    return mailto_url

def create_widgets_ets800():
    global autorefresh_thread
    global stop_autorefresh_event
    #global last_modified_time
    global output

    # Remove all padding
    st.markdown("""
    <style>
        .block-container {
            padding: 30px;
        }
    </style>
    """, unsafe_allow_html=True)
    st.set_page_config(layout="wide")
    with st.sidebar.container():
        st.title("Annotation Settings ⚙️", help="The settings below will affect the speed of the annotation, make sure to adjust them carefully")
        settings.pages = st.text_input("Pages to annotate (e.g 34,35,1-5)", help="highly recommended to speed up annotations")
        settings.site1 = st.text_input("MST site1?", help="Which site on your schematic corresponds to MST site1, or first column on the PMF?\nThis will be used to annotate relays. For example if set to 2, cbuclose(K7_NPNB) will search for 'K7_2' on schematic")
        settings.display_ranges = st.toggle("Display VIranges", help="This might crowd the annotations")
        settings.display_connections = st.toggle("Display connections", help="This might crowd the annotations")
        settings.alias_enable = st.toggle("Alias enable", value=True, help="This will also annotate synonymous or alias nets")
        if settings.alias_enable:
            settings.aliasnotation = st.toggle("Alias notation", help="For example if UPD is forcing a value, a small text will appear below all the alias nets it's connected to")
        st.session_state.autorefresh = st.toggle("Autorefresh", help="This will continuously monitor changes in the stimgen file, and generate annotations automatically")
        st.title("Grotto Suite")
        settings.StimTracer = st.toggle("StimTracer - Coming soon", help="This will use generate advanced annotations by tracing through netlist file")
        TPGenerator = st.toggle("TP Generator - Coming soon", help="This will generate a test plan, extracting the pin level stimulus events abstracted from the tester")
        CodeGenerator = st.toggle("CodeGenLLM - Coming soon", help="This will generate code to a target tester")


    #st.title("Live Annotator",)
    #st.markdown("<h2 style='font-size:30px;'>Live Annotator</h2>", unsafe_allow_html=True)  

    with st.form(key="my_form", border=False):
        #col1, col2 = st.columns([1, 1])
        st.markdown("<h2 style='font-size:30px;'>Live Annotator - ETS800 🖌️</h2>", unsafe_allow_html=True)
        #with col2: st.image("LAimage1.png", width=300)
        if settings.alias_enable: 
            col1, col2, col3, col4 = st.columns([1,1,1,1])
            with col1: settings.stimgen_file_path = st.file_uploader("STIMGEN file")#, width=1)
            with col2: settings.pmf_file_path = st.file_uploader("PMF file")
            with col3: settings.sch_file_path = st.file_uploader("SCH file") #, width=1) 
            with col4: settings.dcfx_file = st.file_uploader("DCFX file") #, width=1) 
        else: 
            col1, col2, col3 = st.columns([1,1,1])
            with col1: settings.stimgen_file_path = st.file_uploader("STIMGEN file")#, width=1)
            with col2: settings.pmf_file_path = st.file_uploader("PMF file")
            with col3: settings.sch_file_path = st.file_uploader("SCH file") #, width=1)                    
        col1, col2, col3 = st.columns([1,1,1])
        if st.session_state.autorefresh:                  
            with col1: generate_button = st.form_submit_button("Autorefresh ON...")
        else:
            with col1:
                generate_button = st.form_submit_button("Generate Annotations")
        with col2: showpdf = st.form_submit_button("Open Schematic")
        with col3:
            Diagnostics = st.form_submit_button("Support")

    settings.console_output = st.empty()
    settings.console_output.empty()

    if sysdebug:
        settings.stimgen_file_path = "C:/Users/a0488620/Documents/VMPrograms/STIM.txt"
        settings.pmf_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS800/BQ79616/EB613968.pmf"
        settings.sch_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS800/BQ79616/BQ79616_HIB.pdf"
        settings.pages = "34,35,36"
        settings.site1 = 2
    settings.output_path = os.path.dirname(settings.sch_file_path) 
    if generate_button:  
        settings.console_output.empty()   
        if settings.alias_enable: 
            settings.dcfx_lookup_table = os.path.join(os.path.dirname(settings.sch_file_path), "dcfx_lookup_table.txt")            
        LA.UI_call_streamlit_ETS800()
    if Diagnostics:
        with st.spinner("Sending diagnostic report..."):
            if create_diagnostic_mailto():
                st.success("✅ Diagnostic report sent successfully!")
            else:
                st.error("❌ Failed to send report")

    if showpdf:
        file_name, file_extension = os.path.splitext(os.path.basename(settings.sch_file_path))
        annotated_file_path = os.path.join(os.path.dirname(settings.sch_file_path), f"{file_name}_annotated{file_extension}")
        #show_pdf_page(sch_file_path, int(input_pages))  
        if os.path.exists(annotated_file_path):
            webbrowser.open_new_tab(annotated_file_path) 
        else:
            st.write("Annotated file not found at path: " + annotated_file_path)
    with st.container():
        if st.button("Show Details"):
            st.code(st.session_state.output, language=None, height=300)

    while st.session_state.autorefresh:
        if os.path.exists(settings.stimgen_file_path):
            current_mtime = os.path.getmtime(settings.stimgen_file_path)
            if st.session_state.last_modified_time != current_mtime:
                #print("File modified, last_modified_time:", st.session_state.last_modified_time, "modified_time:", current_mtime)
                st.session_state.last_modified_time = current_mtime
                while(time.time() - current_mtime < 2.5):# and time.time() - start_time < 10):
                            current_mtime = os.path.getmtime(settings.stimgen_file_path) 
                            st.session_state.last_modified_time = current_mtime
                settings.console_output.empty()
                print("Calling UI_call_streamlit...")
                LA.UI_call_streamlit_ETS800()
                time.sleep(0.5)

def create_widgets_ets364():
    global autorefresh_thread
    global stop_autorefresh_event
    global last_modified_time
    global output

    # Remove all padding
    st.markdown("""
    <style>
        .block-container {
            padding: 30px;
        }
    </style>
    """, unsafe_allow_html=True)
    st.set_page_config(layout="wide")
    with st.sidebar.container():
        st.title("Annotation Settings")
        input_pages = st.text_input("Pages to annotate (e.g 34,35,1-5)", help="highly recommended to speed up annotations")
        display_ranges = st.toggle("Display VIranges", help="This might crowd the annotations")
        display_connections = st.toggle("Display connections", help="This might crowd the annotations")
        site1 = st.text_input("MST site1?", help="Which site on your schematic corresponds to MST site1, or first column on the PMF?\nThis will be used to annotate relays. For example if set to 2, cbuclose(K7_NPNB) will search for 'K7_2' on schematic")
        st.session_state.autorefresh = st.toggle("Autorefresh", help="This will continuously monitor changes in the stimgen file, and generate annotations automatically")
        st.title("Grotto Suite")
        StimTracer = st.toggle("StimTracer - Coming soon", help="This will use generate advanced annotations by tracing through netlist file")
        if StimTracer:
            cbit_file = st.file_uploader("Cbit control file")
            traces_file = st.file_uploader("traces file")
        TPGenerator = st.toggle("TP Generator - Coming soon", help="This will generate a test plan, extracting the pin level stimulus events abstracted from the tester")
        CodeGenerator = st.toggle("CodeGenLLM - Coming soon", help="This will generate code to a target tester")


    #st.title("Live Annotator",)
    #st.markdown("<h2 style='font-size:30px;'>Live Annotator</h2>", unsafe_allow_html=True)  
    with st.form(key="my_form", border=False, ):
        st.markdown("<h2 style='font-size:30px;'>Live Annotator - ETS364</h2>", unsafe_allow_html=True)
        col1, col2, col3 = st.columns([1,1,1])
        with col1: stimgen_file_path = st.file_uploader("STIMGEN file")#, width=1)
        with col2: sch_file_path = st.file_uploader("SCH file")     
        with col3: listProgramSourceFiles = st.file_uploader("Source files containing pin/group declare",accept_multiple_files=True, help="List of source files containing pin/group declare")  
        col1, col2 = st.columns([1,1])
        if st.session_state.autorefresh:                  
            with col1: generate_button = st.form_submit_button("Autorefresh ON...")
        else:
            with col1: generate_button = st.form_submit_button("Generate Annotations...")
        with col2: showpdf = st.form_submit_button("Open Schematic")
    console_output = st.empty()
    console_output.empty()
    if st.session_state.output:
        with console_output.container():
            st.code(st.session_state.output, language=None, height=300)
    if sysdebug:
        stimgen_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS364/EB2494/stimgen_in/THS_STIM.txt"
        sch_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS364/EB2494/THS6222.pdf"
        listProgramSourceFiles = ["C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS364/EB2494/EB249409/EB2494.cpp","C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/ETS364/EB2494/EB249409/EB2494.h"]
        pages = "34,35,36"
        site1 = 2
    if generate_button:  
        console_output.empty()    
        LA.UI_call_streamlit_ETS364(listProgramSourceFiles, console_output, stimgen_file_path, sch_file_path, pages, display_connections, display_ranges, False, sch_file_path, None, site1)
    if showpdf:
        file_name, file_extension = os.path.splitext(os.path.basename(sch_file_path))
        annotated_file_path = os.path.join(os.path.dirname(sch_file_path), f"{file_name}_annotated{file_extension}")
        #show_pdf_page(sch_file_path, int(input_pages))  
        if os.path.exists(annotated_file_path):
            webbrowser.open_new_tab(annotated_file_path) 
        else:
            st.write("Annotated file not found at path: " + annotated_file_path)
    while st.session_state.autorefresh:
        if os.path.exists(stimgen_file_path):
            current_mtime = os.path.getmtime(stimgen_file_path)
            if last_modified_time != current_mtime:
                #print("File modified, last_modified_time:", last_modified_time, "modified_time:", current_mtime)
                last_modified_time = current_mtime
                start_time = time.time()
                while(time.time() - current_mtime < 1.5 and time.time() - start_time < 10):
                            current_mtime = os.path.getmtime(stimgen_file_path)
                            time.sleep(0.1)    
                file_modified = True
            if file_modified :
                file_modified = False
                console_output.empty()
                #print("Calling UI_call_streamlit...")
                LA.UI_call_streamlit_ETS364(console_output, stimgen_file_path, sch_file_path, pages, display_connections, display_ranges, False, sch_file_path, None, site1)

def main():
    with st.sidebar.container():
        instrument = st.selectbox("Select Tester", ["ETS800", "ETS364"])
    if instrument == "ETS800":
        create_widgets_ets800()
    elif instrument == "ETS364":
        create_widgets_ets364()

if __name__ == "__main__":
    main()