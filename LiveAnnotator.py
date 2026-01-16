import pymupdf
import RELAY
import ETS800_parse
import ETS364_parse
import PDFviewer
import PinMapViewer
import PMFtoLookup
import re
import utilities as utils
import streamlit as st
from UI_streamlit import print_to_console
from config import settings
import os
sitenb = 2
items_list = []
UPD_list = []
RELAY_list =[]
SPMB_list =[]
STIMlineNb = 14
#inputs
PMFfile = "Systests/BQ79616_FT/EB613968.pmf"
pdffile = "Systests/BQ79616_FT/BQ79616_HIB.pdf"
STIMfile = "Systests/BQ79616_FT/STIM.txt" #"STIM.txt"

no_connection = True # additional annotation input optional for better readibility
no_ranges = True
#output
OutputPath = "Systests/BQ79616_FT/Output/"

def dcfx_parse(input_file, output_file):
    lookup_lines = []
    
    # Handle both file paths and Streamlit uploaded files
    if hasattr(input_file, 'read'):
        # It's a file-like object from Streamlit
        content = input_file.read().decode('utf-8')
    else:
        # It's a file path string
        with open(input_file, 'r') as f:
            content = f.read()
    
    # Find all object blocks with AltName attribute
    object_pattern = r'<object AltName="([^"]+)"[^>]*>(.*?)</object>'
    objects = re.findall(object_pattern, content, re.DOTALL)
    
    for alt_name, object_content in objects:
        # Find all alias entries in this object
        alias_pattern = r'<alias Kind="Net" Name="[^"]*:(?:\\([^\\]+)\\|([^"\\]+))"/>'
        aliases = []
        for match in re.finditer(alias_pattern, object_content):
            alias = match.group(1) if match.group(1) else match.group(2)
            aliases.append(alias)
        
        # Filter out aliases that start with "page"
        filtered_aliases = [alias for alias in aliases if not alias.startswith('page')]
        
        # Only add to lookup if there are aliases
        if filtered_aliases:
            # Create the lookup line: master_net followed by all aliases
            lookup_line = f"{alt_name} {' '.join(filtered_aliases)}"
            lookup_lines.append(lookup_line)
    
    # Write the lookup table to file
    with open(output_file, 'w') as f:
        for line in lookup_lines:
            f.write(line + '\n')
    
    #print(f"Created lookup table with {len(lookup_lines)} entries at {output_file}")
    return lookup_lines

def count_lines_in_file(file_path):
    try:
        with open(file_path, 'r') as file:
            lines = sum(1 for line in file)
            return lines
    except Exception as e:
        print(f"Error counting lines: {e}")
        return None
def stim_line_file_info(stimgen_file_path):
    lookup_table = []
    with open(stimgen_file_path, 'r') as file:
        for i, line in enumerate(file, start=1):
            match = re.search(r'// line: (\d+) in (.+)$', line)
            if match:
                line_number = int(match.group(1))
                file_name = match.group(2)
                lookup_table.append((i, line_number, file_name))
            else:
                lookup_table.append((i, None, None))
    return lookup_table
def print_lookup_table(lookup_table):
    for row in lookup_table:
        if row[1] is not None and row[2] is not None:
            print(f"{row[0]} {row[1]} {row[2]}")
def print_last_line(ui,file_path):
    with open(file_path, 'r') as file:
        lines = file.readlines()
        if lines:
            #ui.update_text_box("\n")
            ui.update_text_box("Last line excecuted: " + lines[-1].strip())
            return lines[-1].strip()
        else:
            ui.update_text_box("File is empty")
def UI_call(ui, stimgen_file_path, pmf_file_path, sch_file_path, pages,display_connections, display_ranges, display_linefile,output_path, enable_links = False, sitenb=1):

    last_line = print_last_line(ui,stimgen_file_path)
    STIMlineNb = count_lines_in_file(stimgen_file_path)
    line_file_lookup = stim_line_file_info(stimgen_file_path)
    lookup_dict = {row[0]: (row[1], row[2]) for row in line_file_lookup if row[1] is not None and row[2] is not None}
    if STIMlineNb in lookup_dict:
        line_number, file_name = lookup_dict[STIMlineNb]
        ui.update_text_box(f"Line# {line_number} in {file_name}:")
    else:
        line_number, file_name = "not found", "not found"
        ui.update_text_box("Error finding last line")    
    
    PMFtoLookup.create_lookup_table(pmf_file_path, output_path)   
    ui.update_text_box(f"lookup table created at {output_path}/lookup_table.txt for reference")
    
    ui.update_text_box("fetching UPD status up to line")
    UPD_list = ETS800_parse.upd64_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    ui.update_text_box("fetching HSD status up to line")
    HSD_list = ETS800_parse.hsd32_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    ui.update_text_box("fetching relay status up to line")
    RELAY_list = ETS800_parse.relay_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    ui.update_text_box("fetching SPMB status up to line")
    SPMB_list = ETS800_parse.spmb2112_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    ui.update_text_box("fetching APU status up to line")
    APU_list = ETS800_parse.apu32_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    ui.update_text_box("fetching SPU status up to line")
    SPU_list = ETS800_parse.spu2112_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    combined_list = RELAY_list + UPD_list + SPMB_list + APU_list + SPU_list + HSD_list
    #utils.print_items_list(ui, UPD_list)
    ETS800_parse.update_channels(combined_list, output_path + "/lookup_table.txt", underscore_enable=1, sitenb=sitenb)

    ui.update_text_box("\nInstrument Status Summary")
    utils.print_items_list(ui, combined_list)

    ui.update_text_box("\nAnnotating PDF, please wait...")
    annotated_file_path, message = PDFviewer.highlight_channels_in_pdf(ui, combined_list, sch_file_path, output_path, STIMlineNb, line_number, file_name, pages, avoid_overlap = False, no_connection= not display_connections, no_ranges= not display_ranges, line_file_info=display_linefile, enable_links=enable_links)
    
    if pages != "": 
        ui.update_text_box(message)
    if "No valid pages specified" in message:
        return line_number, file_name, last_line
    else:
        ui.update_text_box("Finished! Annotated PDF saved to: \n" + annotated_file_path)
        ui.update_text_box("Please refresh SCH PDF")
        
    #ui.update_text_box("####################################################")
    return line_number, file_name, last_line


def print_last_line_streamlit(console_output, file_path):
    with open(file_path, 'r') as file:
        lines = file.readlines()
        if lines:
            #ui.update_text_box("\n")
            output = "Last line excecuted: " + lines[-1].strip()
            print_to_console(output, console_output)
            return lines[-1].strip()
        else:
            output += "File Empty"
            print_to_console(output, console_output)
def print_items_list_streamlit(items_list, console_output):
    for i, item in enumerate(items_list):
        print_to_console(f"{item}", console_output)


def UI_call_streamlit_ETS800():
    settings.validate()
    settings.set_lookup_table_path()
    
    # output_path = os.path.dirname(settings.output_path)
    print_to_console("Parsing through documents...", settings.console_output, clear=True)
    last_line = print_last_line_streamlit(settings.console_output, settings.stimgen_file_path)
    settings.STIMlineNb = count_lines_in_file(settings.stimgen_file_path)
    line_file_lookup = stim_line_file_info(settings.stimgen_file_path)
    lookup_dict = {row[0]: (row[1], row[2]) for row in line_file_lookup if row[1] is not None and row[2] is not None}
    if settings.STIMlineNb in lookup_dict:
        settings.line_number, settings.file_name = lookup_dict[settings.STIMlineNb]
        print_to_console(f"Line# {settings.line_number} in {settings.file_name}:", settings.console_output)
    else:
        settings.line_number, settings.file_name = "not found", "not found"
        print_to_console("Error finding last line", settings.console_output)
    
    if os.path.exists(settings.output_path + "/lookup_table.txt"):
        print_to_console(f"Pinmap lookup table found: {settings.output_path}/lookup_table.txt", settings.console_output)
    else:
        PMFtoLookup.create_lookup_table(settings.pmf_file_path, settings.output_path) 
        print_to_console(f"Pinmap lookup table created at {settings.output_path}/lookup_table.txt", settings.console_output) 
    
    if settings.alias_enable and settings.dcfx_lookup_table is not None and os.path.exists(settings.dcfx_lookup_table):
        print_to_console(f"DCFX lookup table found: {settings.dcfx_lookup_table}", settings.console_output)
    elif settings.alias_enable:
        try:
            dcfx_parse(settings.dcfx_file, settings.dcfx_lookup_table)
            print_to_console(f"DCFX lookup table created at {settings.dcfx_lookup_table}", settings.console_output)
        except:
            print_to_console("Error creating DCFX lookup table", settings.console_output)
    print_to_console("Building instrument status summary...", settings.console_output, clear=True)
    print_to_console("fetching UPD status up to line", settings.console_output)
    UPD_list = ETS800_parse.upd64_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    print_to_console("fetching HSD status up to line", settings.console_output)
    HSD_list = ETS800_parse.hsd32_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    print_to_console("fetching relay status up to line", settings.console_output)
    RELAY_list = ETS800_parse.relay_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    print_to_console("fetching SPMB status up to line", settings.console_output)
    SPMB_list = ETS800_parse.spmb2112_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    print_to_console("fetching APU status up to line", settings.console_output)
    APU_list = ETS800_parse.apu32_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    print_to_console("fetching SPU status up to line", settings.console_output)
    SPU_list = ETS800_parse.spu2112_parse(settings.stimgen_file_path, settings.STIMlineNb, settings.output_path + "/lookup_table.txt")
    settings.combined_list = RELAY_list + UPD_list + SPMB_list + APU_list + SPU_list + HSD_list
    #utils.print_items_list(ui, UPD_list)
    ETS800_parse.update_channels(settings.combined_list, settings.output_path + "/lookup_table.txt", underscore_enable=1, sitenb=sitenb)

    print_to_console("Instrument Status Summary", settings.console_output)
    print_items_list_streamlit(settings.combined_list, settings.console_output)
    print_to_console("Annotating PDF, please wait...", settings.console_output)

    annotated_file_path, message = PDFviewer.highlight_channels_in_pdf_streamlit()
    
    if settings.pages != "": 
        print_to_console(message, settings.console_output)
    if "No valid pages specified" in message:
        return settings.line_number, settings.file_name, last_line
    else:
        print_to_console("Finished! Annotated PDF saved to: \n" + annotated_file_path, settings.console_output)
        print_to_console("Please refresh SCH PDF", settings.console_output)
        
    return settings.line_number, settings.file_name, last_line



#####################ETS364##################
class MatchReplace:
    def __init__(self, match_string, prefix_string):
        self.match_string = match_string
        self.prefix_string = prefix_string

match_replaces = [
    MatchReplace("msgroupstat", ""),
    MatchReplace("qmsset", ""),
    MatchReplace("qmsmv", ""),
    MatchReplace("dpinviset", ""),
    MatchReplace("dpinmv", ""),
    MatchReplace("dpinmi", ""),
    MatchReplace("apu12set", ""),
    MatchReplace("apu12mv", ""),
    MatchReplace("apuset", ""),
    MatchReplace("sp100clamp", ""),
    MatchReplace("sp100mi", ""),
    MatchReplace("sp100set", ""),
    MatchReplace("apumi", ""),
]


def UI_call_streamlit_ETS364(listProgramSourceFiles, console_output, stimgen_file_path, sch_file_path, pages,display_connections, display_ranges, display_linefile,output_path, enable_links = False, sitenb=1):
    output_path = os.path.dirname(output_path)
    print_to_console("Generating annotated schematic...", console_output, clear=True)
    last_line = print_last_line_streamlit(console_output, stimgen_file_path)
    STIMlineNb = count_lines_in_file(stimgen_file_path)
    line_file_lookup = stim_line_file_info(stimgen_file_path)
    lookup_dict = {row[0]: (row[1], row[2]) for row in line_file_lookup if row[1] is not None and row[2] is not None}
    if STIMlineNb in lookup_dict:
        line_number, file_name = lookup_dict[STIMlineNb]
        print_to_console(f"Line# {line_number} in {file_name}:", console_output)
    else:
        line_number, file_name = "not found", "not found"
        print_to_console("Error finding last line", console_output)
    
    #generating lookup table
    found, table_str = ETS364_parse.create_lookup_from_groupset(src_file=stimgen_file_path,lookup_file="lookup_table.txt",placeholder_nameset=False,createfile=True) 
    if(not found): 
        print_to_console("No groupsets found in stimgen file", console_output)
        print_to_console("Searching for pindefs in source files...", console_output)
        print_to_console(str(listProgramSourceFiles), console_output)
        ETS364_parse.write_lookup_table(listProgramSourceFiles, output_path + "/lookup_table.txt")
    ETS364_parse.write_annotated_stim_file(stimgen_file_path, match_replaces, output_path + "/lookup_table.txt", output_path)
    
    print_to_console("fetching UPD status up to line", console_output)
    #UPD_list = ETS800_parse.upd64_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    print_to_console("fetching HSD status up to line", console_output)
    #HSD_list = ETS800_parse.hsd32_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    print_to_console("fetching relay status up to line", console_output)
    #RELAY_list = ETS800_parse.relay_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    print_to_console("fetching SPMB status up to line", console_output)
    #SPMB_list = ETS800_parse.spmb2112_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    print_to_console("fetching APU status up to line", console_output)
    #APU_list = ETS800_parse.apu32_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    print_to_console("fetching SPU status up to line", console_output)
    #SPU_list = ETS800_parse.spu2112_parse(stimgen_file_path, STIMlineNb, output_path + "/lookup_table.txt")
    #combined_list = RELAY_list + UPD_list + SPMB_list + APU_list + SPU_list + HSD_list
    #utils.print_items_list(ui, UPD_list)
    #ETS800_parse.update_channels(combined_list, output_path + "/lookup_table.txt", underscore_enable=1, sitenb=sitenb)

    print_to_console("Instrument Status Summary", console_output)
    #print_items_list_streamlit(combined_list, console_output)
    print_to_console("Annotating PDF, please wait...", console_output)

    #annotated_file_path, message = PDFviewer.highlight_channels_in_pdf_streamlit(combined_list, sch_file_path, output_path, STIMlineNb, line_number, file_name, pages, avoid_overlap = False, no_connection= not display_connections, no_ranges= not display_ranges, line_file_info=display_linefile, enable_links=enable_links)
    
    # if pages != "": 
    #     print_to_console(message, console_output)
    # if "No valid pages specified" in message:
    #     return line_number, file_name, last_line
    # else:
    #     print_to_console("Finished! Annotated PDF saved to: \n" + annotated_file_path, console_output)
    #     print_to_console("Please refresh SCH PDF", console_output)
        
    return line_number, file_name, last_line



def clear_stimgen(stimgen_file_path):
    with open(stimgen_file_path, 'w') as file:
        file.truncate(0)