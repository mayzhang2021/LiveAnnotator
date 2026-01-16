import pymupdf
import RELAY
import UPD64
import PDFviewer
import PinMapViewer

def print_row_at_line_number(line_number, file_name):
    try:
        with open(file_name, 'r') as file:
            for i, line in enumerate(file, start=1):
                if i == line_number:
                    print(line.strip())
                    return
            print(f"Line number {line_number} not found in file {file_name}")
    except FileNotFoundError:
        print(f"File '{file_name}' not found.")
    except Exception as e:
        print(f"An error occurred: {e}")
RELAY_list =[]
PDFfile = "6578864B.pdf"
txtfile = "6578864B_lookup.txt"
STIMfile2 = "6578864B_STIM_debug.txt"
STIMfile = "6578864B_STIM.txt"
Groupmapfile = "6578864B_groupmap.txt"
STIMlineNb = 970 #conty starts line 947 and ends at 1111

PDFviewer.annotate_from_lookup_table("THS_lookupRelay.txt", "THS.pdf")
#RELAY.print_cbit_rows(STIMfile2, STIMlineNb)

'''
print("fetching relay status until STIM row %d:" % STIMlineNb)
RELAY.Relay_parse_364_2(STIMfile2, STIMlineNb, RELAY_list, Groupmapfile)
#RELAY.Relay_parse_364(STIMfile, STIMlineNb, RELAY_list)

#RELAY.expand_group_channels(RELAY_list, Groupmapfile)

for i, item in enumerate(RELAY_list):
    print(f"{item}")
 
 
# for i, item in enumerate(RELAY_list): #printing only closed relays
#     if(item.state == "CLOSED"):
#         print(item)

print("Ending at row %d:" % STIMlineNb)
print_row_at_line_number(STIMlineNb, STIMfile2)

#PDFviewer.annotate_from_lookup_table(txtfile, PDFfile)
#PDFviewer.highlight_channels_in_pdf(RELAY_list, "6578864B.pdf", STIMlineNb)

PDFviewer.annotate_and_highlight("6578864B.pdf", "6578864B_lookup.txt", RELAY_list, STIMlineNb)'''