import pymupdf
import fitz
import os
import re
from config import settings
fontsize = 5
aliasfontsize = 3
strongopacity = 0.8
lightopacity = 0.3
line_file_info = False
enable_links = False
avoid_overlap=False
def estimate_text_width(text, font_size):
    # This is a rough estimate and may not be accurate for all fonts and text
    return len(text) * font_size * 0.5
# PDFviewer.py:get_nearby_annotations
def get_nearby_annotations(page, rect, threshold=10):
    """
    Return a list of annotations that lie within *threshold* points
    of the supplied rectangle (or point).

    ``rect`` can be:
        * (x0, y0, x1, y1) – a full rectangle, or
        * (x, y)            – a point; it will be treated as a zero‑size
          rectangle (x, y, x, y).
    """
    # Normalise to a 4‑tuple
    if len(rect) == 2:                     # a point
        rect = (rect[0], rect[1], rect[0], rect[1])
    elif len(rect) != 4:
        raise ValueError("rect must be 2‑ or 4‑tuple")

    nearby_annotations = []
    for annot in page.annots():
        annot_rect = annot.rect
        if (abs(annot_rect[0] - rect[0]) < threshold or
            abs(annot_rect[2] - rect[0]) < threshold or
            abs(annot_rect[0] - rect[2]) < threshold or
            abs(annot_rect[2] - rect[2]) < threshold) and \
           (abs(annot_rect[1] - rect[1]) < threshold or
            abs(annot_rect[3] - rect[1]) < threshold or
            abs(annot_rect[1] - rect[3]) < threshold or
            abs(annot_rect[3] - rect[3]) < threshold):
            nearby_annotations.append(annot)
    return nearby_annotations

######LINKS######
def search_keywords(pdf_document, keywords, pages_to_process=None):
    results = []
    for keyword in keywords:
        count = 0
        keyword_results = []
        for page_num in pages_to_process:
            page = pdf_document[page_num]
            words = page.get_text("words")
            for word in words:
                text = word[4]  # The text of the word
                if text == keyword:
                    count += 1
                    rect = fitz.Rect(word[0], word[1], word[2], word[3])  # The rectangle coordinates of the word
                    x0, y0, x1, y1 = rect.x0, rect.y0, rect.x1, rect.y1
                    keyword_results.append({"x0": x0, "y0": y0, "x1": x1, "y1": y1, "page": page_num + 1})
        keyword_results.sort(key=lambda x: x["x0"])  # Sort the results by increasing x0
        if count > 1:
            results.append({"keyword": keyword, "coordinates": keyword_results})
    return results, count
scale = 0.25
def draw_triangle(page, x0, x1, y0, y1, direction, color=(0, 0, 1)):
    if direction == 'left':
        triangle_points = [
            (x0 - 25 * scale, y0 + (y1 - y0) / 2),
            (x0, y0),
            (x0, y1)
        ]
    elif direction == 'right':
        triangle_points = [
            (x1 + 25 * scale, y0 + (y1 - y0) / 2),
            (x1, y0),
            (x1, y1)
        ]
    else:
        raise ValueError("Invalid direction. Must be 'left' or 'right'.")
    triangle_points.append(triangle_points[0])
    page.draw_polyline(triangle_points, color=color)
offsetx = - 160
offsety = - 50
widthfactor = -0.13
heightfactor = -0.09
zoomfactor = 1.5
def insert_links(pdf_document, results, pages_to_process):
    for result in results:
        keyword = result["keyword"]
        # if keyword == "SPMB_6_FMUX0_2":
        #     print("SPMB_6_FMUX0_2")
        coordinates = result["coordinates"]
        coordinates.sort(key=lambda x: (x["x0"], x["y0"]))  # Sort the coordinates by increasing x0 and then y0
        num_coordinates = len(coordinates)

        for i, coordinate in enumerate(coordinates):
            page = pdf_document[coordinate["page"] - 1]
            x0, y0, x1, y1 = coordinate["x0"], coordinate["y0"], coordinate["x1"], coordinate["y1"]

            # Create links to the left and right of the keyword
            if i == 0:
                # First keyword, link right to next keyword and left to last keyword
                next_coordinate = coordinates[1]
                prev_coordinate = coordinates[num_coordinates-1]
            elif i == num_coordinates - 1:
                # Last keyword, link right to first keyword and left to previous keyword
                next_coordinate = coordinates[0]
                prev_coordinate = coordinates[i - 1]
            else:
                # Middle keywords, link right to next keyword and left to previous keyword
                next_coordinate = coordinates[i + 1]
                prev_coordinate = coordinates[i - 1]
                
             # Draw a box around next_coordinate
            '''next_page = pdf_document[next_coordinate["page"] - 1]
            next_rect = fitz.Rect(next_coordinate["x0"], next_coordinate["y0"], next_coordinate["x1"], next_coordinate["y1"])
            next_page.draw_rect(next_rect, color=(1, 0, 0), width=2)
            # Draw a box around prev_coordinate
            prev_page = pdf_document[prev_coordinate["page"] - 1]
            prev_rect = fitz.Rect(prev_coordinate["x0"], prev_coordinate["y0"], prev_coordinate["x1"], prev_coordinate["y1"])
            prev_page.draw_rect(prev_rect, color=(0, 1, 0), width=2)'''
            
            next_page = pdf_document[next_coordinate["page"] - 1]           
            previous_page = pdf_document[prev_coordinate["page"] - 1]
            next_page_width, next_page_height = next_page.rect.width, next_page.rect.height
            prev_page_width, prev_page_height = previous_page.rect.width, previous_page.rect.height
            offset_x, offset_y = next_page_width * widthfactor, next_page_height * heightfactor  # 10% of the page width

            # Create link to the right
            link_rect = fitz.Rect(x1, y0, x1 + 20, y1)  # Circle to the right
            link = {
                "kind": fitz.LINK_GOTO,
                "page": next_coordinate["page"] - 1,
                "from": link_rect,
                "to": fitz.Point(next_coordinate["x0"] + offset_x, next_coordinate["y0"] + offset_y),
                "zoom": zoomfactor
            }
            page.insert_link(link)
            draw_triangle(page, x0, x1, y0, y1, 'right')
            offset_x, offset_y = prev_page_width * widthfactor, prev_page_height * heightfactor  # 10% of the page width
            # Create link to the left
            link_rect = fitz.Rect(x0 - 20, y0, x0, y1)  # Circle to the left
            link = {
                "kind": fitz.LINK_GOTO,
                "page": prev_coordinate["page"] - 1,
                "from": link_rect,
                "to": fitz.Point(prev_coordinate["x0"] + offset_x, prev_coordinate["y0"] + offset_y),
                "zoom": zoomfactor
            }
            page.insert_link(link)
            draw_triangle(page, x0, x1, y0, y1, 'left')

def insert_links_beta(pdf_document, results, pages_to_process):
    for result in results:
        keyword = result["keyword"]
        # if keyword == "SPMB_6_FMUX0_2":
        #     print("SPMB_6_FMUX0_2")
        coordinates = result["coordinates"]
        coordinates.sort(key=lambda x: (x["x0"], x["y0"]))  # Sort the coordinates by increasing x0 and then y0
        num_coordinates = len(coordinates)

        for i, coordinate in enumerate(coordinates):
            page = pdf_document[coordinate["page"] - 1]
            x0, y0, x1, y1 = coordinate["x0"], coordinate["y0"], coordinate["x1"], coordinate["y1"]

            # Create links to the left and right of the keyword
            if i == 0:
                # First keyword, link right to next keyword and left to last keyword
                next_coordinate = coordinates[1]
                prev_coordinate = coordinates[num_coordinates-1]
            elif i == num_coordinates - 1:
                # Last keyword, link right to first keyword and left to previous keyword
                next_coordinate = coordinates[0]
                prev_coordinate = coordinates[i - 1]
            else:
                # Middle keywords, link right to next keyword and left to previous keyword
                next_coordinate = coordinates[i + 1]
                prev_coordinate = coordinates[i - 1]
                
             # Draw a box around next_coordinate
            '''next_page = pdf_document[next_coordinate["page"] - 1]
            next_rect = fitz.Rect(next_coordinate["x0"], next_coordinate["y0"], next_coordinate["x1"], next_coordinate["y1"])
            next_page.draw_rect(next_rect, color=(1, 0, 0), width=2)
            # Draw a box around prev_coordinate
            prev_page = pdf_document[prev_coordinate["page"] - 1]
            prev_rect = fitz.Rect(prev_coordinate["x0"], prev_coordinate["y0"], prev_coordinate["x1"], prev_coordinate["y1"])
            prev_page.draw_rect(prev_rect, color=(0, 1, 0), width=2)'''
            
            next_page = pdf_document[next_coordinate["page"] - 1]           
            previous_page = pdf_document[prev_coordinate["page"] - 1]
            next_page_width, next_page_height = next_page.rect.width, next_page.rect.height
            prev_page_width, prev_page_height = previous_page.rect.width, previous_page.rect.height
            offset_x, offset_y = next_page_width * widthfactor, next_page_height * heightfactor  # 10% of the page width

            page_center_x = next_page_width / 2
            page_center_y = next_page_height / 2
            link_center_x = (next_coordinate["x0"] + next_coordinate["x1"]) / 2
            link_center_y = (next_coordinate["y0"] + next_coordinate["y1"]) / 2
            offset_x = page_center_x - link_center_x
            offset_y = page_center_y - link_center_y
            zoom_x = next_page_width / (next_coordinate["x1"] - next_coordinate["x0"])
            zoom_y = next_page_height / (next_coordinate["y1"] - next_coordinate["y0"])
            link_rect = fitz.Rect(x1, y0, x1 + 20, y1)  # Circle to the right
            link = {
                "kind": fitz.LINK_GOTO,
                "page": next_coordinate["page"] - 1,
                "from": link_rect,
                "to": fitz.Point(next_coordinate["x0"] + offset_x, next_coordinate["y0"] + offset_y),
                "zoom": 1.5
            }
            # Create link to the right
            link_rect = fitz.Rect(x1, y0, x1 + 20, y1)  # Circle to the right
            # link = {
            #     "kind": fitz.LINK_GOTO,
            #     "page": next_coordinate["page"] - 1,
            #     "from": link_rect,
            #     "to": fitz.Point(next_coordinate["x0"] + offset_x, next_coordinate["y0"] + offset_y),
            #     "zoom": zoomfactor
            # }
            page.insert_link(link)
            draw_triangle(page, x0, x1, y0, y1, 'right')
            offset_x, offset_y = prev_page_width * widthfactor, prev_page_height * heightfactor  # 10% of the page width
            # Create link to the left
            link_rect = fitz.Rect(x0 - 20, y0, x0, y1)  # Circle to the left
            link = {
                "kind": fitz.LINK_GOTO,
                "page": prev_coordinate["page"] - 1,
                "from": link_rect,
                "to": fitz.Point(prev_coordinate["x0"] + offset_x, prev_coordinate["y0"] + offset_y),
                "zoom": zoomfactor
            }
            page.insert_link(link)
            draw_triangle(page, x0, x1, y0, y1, 'left')


def highlight_channels_in_pdf(ui, items_list, pdf_file_name, output_path, STIMlineNb, line_number, file_name, pages=None, avoid_overlap=False, no_connection=False, no_ranges=False, line_file_info=False, enable_links=False):
    doc = pymupdf.open(pdf_file_name)
    page_count = doc.page_count
    message = "Annotated page(s) " + pages
    if pages is None or pages == "":
        pages_to_process = range(doc.page_count)
    else:
        pages_to_process = []
        for page_range in pages.split(','):
            if '-' in page_range:
                try:
                    start_page, end_page = map(int, page_range.split('-'))
                    if start_page > end_page:
                        message = "Invalid page range: " + page_range + ". Skipping..."
                        continue
                    if start_page < 1 or end_page > doc.page_count:
                        message = "Invalid page range: " + page_range + ". Page numbers must be between 1 and " + str(doc.page_count) + ". Skipping..."
                        continue
                    pages_to_process.extend(range(start_page - 1, end_page))
                except ValueError:
                    message = "Invalid page range: " + page_range + ". Skipping..."
                    continue
            else:
                try:
                    page_number = int(page_range)
                    if page_number < 1 or page_number > doc.page_count:
                        message = "Invalid page number: " + page_range + ". Page numbers must be between 1 and " + str(doc.page_count) + ". Skipping..."
                        continue
                    pages_to_process.append(page_number - 1)
                except ValueError:
                    message = "Invalid page number: " + page_range + ". Skipping..."
                    continue
        pages_to_process = set(pages_to_process)  # remove duplicates
        if not pages_to_process:
            message = "No valid pages specified. Please check the page range or page numbers."
            return None, message
    
    for page_num in pages_to_process:
        page = doc.load_page(page_num)
        text = page.get_text("words")
        for item in items_list:
            if(item.resource == "CBU"):
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        instance = page.add_highlight_annot(rect)
                        if item.state == "CLOSED":
                            instance.set_colors(stroke=(0,0,1))
                            instance.set_opacity(strongopacity)
                            instance.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.state}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        #print("adding text: " + text_to_add)
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "UPD64"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and not no_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and not no_ranges:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and not no_connection:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "HSD32"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and not no_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and not no_ranges:
                            text_to_add += f", {item.irange}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "ExtCbit"):
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, rect)
                            if nearby_annotations:
                                # adjust the annotation position to avoid overlap
                                rect = (rect[0] + 10, rect[1])
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "SPMB"):
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        if item.mode == "ON":
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}, Subchannel: {item.subchannel}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.subchannel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        if item.mode == "ON":
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}, {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "APU32"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and no_ranges == False:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and no_ranges == False:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and no_connection == False:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        text_width = estimate_text_width(text_to_add, fontsize)
                        text_rect = (rect[0], rect[1])
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, text_rect)
                            if nearby_annotations:
                                # adjust the text position to avoid overlap
                                text_rect = (text_rect[0] + text_width + 10, text_rect[1])
                        page.insert_text(text_rect, text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        #page.insert_text((rect[0], rect[1]), text_to_add, fontsize, rotate=0, overlay=True)
            if(item.resource == "SPU2112"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,0,1))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and no_ranges == False:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and no_ranges == False:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and no_connection == False:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {line_number} in {file_name}"
                        text_width = estimate_text_width(text_to_add, fontsize)
                        text_rect = (rect[0], rect[1])
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, text_rect)
                            if nearby_annotations:
                                # adjust the text position to avoid overlap
                                text_rect = (text_rect[0] + text_width + 10, text_rect[1])
                        page.insert_text(text_rect, text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        #page.insert_text((rect[0], rect[1]), text_to_add, fontsize, rotate=0, overlay=True)            
    annotated_file_path = os.path.join(output_path, os.path.basename(pdf_file_name).replace(".pdf", "_annotated.pdf"))
    #print("Annotated PDF saved to: " + annotated_file_path)

            
    if enable_links:
        keywords = []
        for item in items_list:
            keywords.append(item.channel)
            if item.resource == "SPMB":
                keywords.append(item.subchannel)
        #ui.update_text_box("Enabling links...")
        doc.save(annotated_file_path)
        results, count = search_keywords(doc, keywords,pages_to_process)
        insert_links(doc, results, pages_to_process)
    doc.save(annotated_file_path)
    return annotated_file_path, message

def find_alias_nets(filename, target_net):
    with open(filename, 'r') as file:
        for line in file:
            # Split the line into individual nets
            nets = line.strip().split()
            
            # Check if target net is in this line (case-insensitive)
            nets_lower = [net.lower() for net in nets]
            if target_net.lower() in nets_lower:
                # Return all other nets except the target (preserve original case)
                alias_nets = [net for net in nets if net.lower() != target_net.lower()]
                return alias_nets
    
    # Return empty list if net not found
    return []

def stim_tracer(text_to_add, pages_to_process, aliases, doc, item):
    for page_num2 in pages_to_process:
        page2 = doc.load_page(page_num2)
        text2 = page2.get_text("words")
        for alias in aliases:
            pattern2 = re.compile(r'\b' + re.escape(alias) + r'\b', re.IGNORECASE)
            for word2 in text2:
                if pattern2.match(word2[4]):
                    rect2 = word2[0:4]  # x0, y0, x1, y1
                    annot = page2.add_highlight_annot(rect2)
                    if "OFF" not in text_to_add:
                        annot.set_colors(stroke=(0,0,1))
                    annot.set_opacity(lightopacity)
                    annot.update()
                    if settings.aliasnotation:
                        if "OFF" not in text_to_add:
                            page2.insert_text((rect2[0], rect2[3]), text_to_add + " (" + item.channel + ")", fontsize=aliasfontsize, rotate=0, overlay=True)                        

def highlight_channels_in_pdf_streamlit():
    doc = pymupdf.open(settings.sch_file_path)
    page_count = doc.page_count
    message = "Annotated page(s) " + settings.pages
    if settings.pages is None or settings.pages == "":
        pages_to_process = range(doc.page_count)
    else:
        pages_to_process = []
        for page_range in settings.pages.split(','):
            if '-' in page_range:
                try:
                    start_page, end_page = map(int, page_range.split('-'))
                    if start_page > end_page:
                        message = "Invalid page range: " + page_range + ". Skipping..."
                        continue
                    if start_page < 1 or end_page > doc.page_count:
                        message = "Invalid page range: " + page_range + ". Page numbers must be between 1 and " + str(doc.page_count) + ". Skipping..."
                        continue
                    pages_to_process.extend(range(start_page - 1, end_page))
                except ValueError:
                    message = "Invalid page range: " + page_range + ". Skipping..."
                    continue
            else:
                try:
                    page_number = int(page_range)
                    if page_number < 1 or page_number > doc.page_count:
                        message = "Invalid page number: " + page_range + ". Page numbers must be between 1 and " + str(doc.page_count) + ". Skipping..."
                        continue
                    pages_to_process.append(page_number - 1)
                except ValueError:
                    message = "Invalid page number: " + page_range + ". Skipping..."
                    continue
        pages_to_process = set(pages_to_process)  # remove duplicates
        if not pages_to_process:
            message = "No valid pages specified. Please check the page range or page numbers."
            return None, message
    
    for page_num in pages_to_process:
        page = doc.load_page(page_num)
        text = page.get_text("words")
        for item in settings.combined_list:
            if settings.alias_enable: aliases = find_alias_nets(settings.dcfx_lookup_table, item.channel)
            if(item.resource == "CBU"):
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        instance = page.add_highlight_annot(rect)
                        if item.state == "CLOSED":
                            instance.set_colors(stroke=(0,1,0))
                            instance.set_opacity(strongopacity)
                            instance.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.state}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        #print("adding text: " + text_to_add)
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "UPD64"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text                
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and settings.display_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and settings.display_ranges:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and settings.display_connections:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, aliases, doc, item)
            if(item.resource == "HSD32"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and settings.display_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and settings.display_ranges:
                            text_to_add += f", {item.irange}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, aliases, doc, item)
            if(item.resource == "ExtCbit"):
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, rect)
                            if nearby_annotations:
                                # adjust the annotation position to avoid overlap
                                rect = (rect[0] + 10, rect[1])
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
            if(item.resource == "SPMB"):
                if settings.alias_enable: subaliases = find_alias_nets(settings.dcfx_lookup_table, item.subchannel)
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        if item.mode == "ON":
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}, Subchannel: {item.subchannel}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, subaliases, doc, item)
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.subchannel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        if item.mode == "ON":
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}, {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        page.insert_text((rect[0], rect[1]), text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, aliases, doc, item)
            if(item.resource == "APU32"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and settings.display_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and settings.display_ranges:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and settings.display_ranges:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        text_width = estimate_text_width(text_to_add, fontsize)
                        text_rect = (rect[0], rect[1])
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, text_rect)
                            if nearby_annotations:
                                # adjust the text position to avoid overlap
                                text_rect = (text_rect[0] + text_width + 10, text_rect[1])
                        page.insert_text(text_rect, text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, aliases, doc, item)
                        #page.insert_text((rect[0], rect[1]), text_to_add, fontsize, rotate=0, overlay=True)
            if(item.resource == "SPU2112"): 
                # Create a regular expression pattern that matches the entire word
                pattern = re.compile(r'\b' + re.escape(item.channel) + r'\b')
                # Find all occurrences of the pattern in the text
                for word in text:
                    if pattern.match(word[4]):
                        rect = word[0:4]  # x0, y0, x1, y1
                        annot = page.add_highlight_annot(rect)
                        # Add text next to the highlighted text
                        text_to_add = f"{item.mode}"
                        if item.force_value is not None and "OFF" not in item.mode:
                            text_to_add += f", {item.force_value}"
                            annot.set_colors(stroke=(0,1,0))
                            annot.set_opacity(strongopacity)
                            annot.update()
                        if item.vrange is not None and settings.display_ranges:
                            text_to_add += f", {item.vrange}"
                        if item.irange is not None and settings.display_ranges:
                            text_to_add += f", {item.irange}"
                        if item.connection is not None and settings.display_ranges:
                            text_to_add += f", {item.connection}"
                        if line_file_info: 
                            text_to_add += f", {settings.line_number} in {settings.file_name}"
                        text_width = estimate_text_width(text_to_add, fontsize)
                        text_rect = (rect[0], rect[1])
                        if avoid_overlap:
                            nearby_annotations = get_nearby_annotations(page, text_rect)
                            if nearby_annotations:
                                # adjust the text position to avoid overlap
                                text_rect = (text_rect[0] + text_width + 10, text_rect[1])
                        page.insert_text(text_rect, text_to_add, fontsize=fontsize, rotate=0, overlay=True)
                        if settings.alias_enable:
                            stim_tracer(text_to_add, pages_to_process, aliases, doc, item)
                        #page.insert_text((rect[0], rect[1]), text_to_add, fontsize, rotate=0, overlay=True)            
    annotated_file_path = os.path.join(settings.output_path, os.path.basename(settings.sch_file_path).replace(".pdf", "_annotated.pdf"))
    #print("Annotated PDF saved to: " + annotated_file_path)

            
    if enable_links:
        keywords = []
        for item in settings.items_list:
            keywords.append(item.channel)
            if item.resource == "SPMB":
                keywords.append(item.subchannel)
        #ui.update_text_box("Enabling links...")
        doc.save(annotated_file_path)
        results, count = search_keywords(doc, keywords,pages_to_process)
        insert_links(doc, results, pages_to_process)
    doc.save(annotated_file_path)
    return annotated_file_path, message



# ════════════════════════════════════════════════════════════════════════════
# PDF ANALYSIS TOOLS (merged from probe_pdf_structure.py + build_page_hierarchy.py)
# ════════════════════════════════════════════════════════════════════════════

def probe_pdf_structure(pdf_path):
    """
    Analyze PDF structure: metadata, TOC, title blocks, page info.
    Saves report to *_probe.json
    """
    doc = pymupdf.open(pdf_path)
    report = {}

    # Basic info
    report["page_count"] = doc.page_count
    report["metadata"] = doc.metadata

    # TOC
    toc = doc.get_toc()
    report["toc"] = toc
    print(f"\n{'='*60}")
    print(f"FILE : {pdf_path}")
    print(f"PAGES: {doc.page_count}")
    print(f"\n--- PDF METADATA ---")
    for k, v in doc.metadata.items():
        if v:
            print(f"  {k}: {v}")

    print(f"\n--- PDF BOOKMARKS (TOC) ---")
    if toc:
        for level, title, page in toc:
            indent = "  " * (level - 1)
            print(f"  {indent}[L{level}] p{page}: {title}")
    else:
        print("  (none)")

    # Per-page analysis
    print(f"\n--- PER-PAGE TITLE BLOCK (bottom-right 40% x 20%) ---")
    page_info = []
    for page_num in range(min(doc.page_count, 20)):
        page = doc.load_page(page_num)
        w, h = page.rect.width, page.rect.height

        title_rect = pymupdf.Rect(w * 0.0, h * 0.80, w, h)
        title_text = page.get_text("text", clip=title_rect).strip()

        top_rect = pymupdf.Rect(0, 0, w, h * 0.08)
        top_text = page.get_text("text", clip=top_rect).strip()

        words = [w[4] for w in page.get_text("words")]
        path_pattern = re.compile(r'[\\\\\/][A-Z][A-Z0-9_\\\\\/]+', re.IGNORECASE)
        paths_found = path_pattern.findall(" ".join(words))
        sheet_pattern = re.compile(r'[Ss]heet\s+(\d+)\s+[Oo]f\s+(\d+)')
        sheet_match = sheet_pattern.search(title_text)

        info = {
            "page": page_num + 1,
            "title_block_text": title_text[:300],
            "top_text": top_text[:200],
            "sheet_x_of_y": sheet_match.groups() if sheet_match else None,
            "path_patterns": list(set(paths_found))[:10],
        }
        page_info.append(info)

        print(f"\n  Page {page_num+1}:")
        if top_text:
            print(f"    TOP STRIP: {repr(top_text[:120])}")
        print(f"    TITLE BLOCK: {repr(title_text[:200])}")
        if info["sheet_x_of_y"]:
            print(f"    Sheet: {info['sheet_x_of_y'][0]} of {info['sheet_x_of_y'][1]}")
        if paths_found:
            print(f"    Path patterns: {list(set(paths_found))[:5]}")

    report["pages"] = page_info

    # Cross-page net analysis
    print(f"\n--- CROSS-PAGE NETS (top 20, first 10 pages) ---")
    net_pages = {}
    for page_num in range(min(doc.page_count, 10)):
        page = doc.load_page(page_num)
        words = page.get_text("words")
        for word in words:
            text = word[4]
            if re.match(r'^[A-Z][A-Z0-9_]{3,}$', text):
                net_pages.setdefault(text, set()).add(page_num + 1)

    cross = {k: sorted(v) for k, v in net_pages.items() if len(v) > 1}
    cross_sorted = sorted(cross.items(), key=lambda x: -len(x[1]))[:20]
    for net, pages in cross_sorted:
        print(f"  {net:40s} → pages {pages}")

    report["cross_page_nets_sample"] = {k: v for k, v in cross_sorted}

    # Save report
    out_path = pdf_path.replace(".pdf", "_probe.json")
    with open(out_path, "w", encoding="utf-8") as f:
        import json
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)
    print(f"\n=> Full report saved to: {out_path}")
    doc.close()
    return report


# Module instance pattern: "nezha_module<page51_i11>(45)"
RE_MODULE = re.compile(
    r'^(?P<module>[A-Za-z]\w+)<page(?P<src_page>\d+)_i(?P<inst>\d+)>\((?P<pdf_page>\d+)\)$'
)


def parse_module_instances(toc):
    """Extract module instance entries from the TOC."""
    module_groups = {}

    for level, title, _page in toc:
        m = RE_MODULE.match(title.strip())
        if not m:
            continue
        mod_name = m.group("module")
        module_groups.setdefault(mod_name, []).append({
            "instance": int(m.group("inst")),
            "src_page": int(m.group("src_page")),
            "pdf_page": int(m.group("pdf_page")),
        })

    for mod in module_groups:
        module_groups[mod].sort(key=lambda x: x["pdf_page"])

    return module_groups


def build_hierarchy(pdf_path):
    """Parse module instances from PDF TOC and build hierarchy."""
    doc = pymupdf.open(pdf_path)
    toc = doc.get_toc()
    doc.close()

    if not toc:
        print("WARNING: No TOC/bookmarks found in this PDF.")
        return None

    module_groups = parse_module_instances(toc)

    if not module_groups:
        print("WARNING: No module instances found in TOC.")
        return None

    result = {}
    for mod_name, instances in module_groups.items():
        result[mod_name] = {
            "instance_count": len(instances),
            "src_page": instances[0]["src_page"],
            "pdf_pages": [i["pdf_page"] for i in instances],
            "instances": instances,
        }

    # Console summary
    print(f"\n--- MODULE INSTANCES in {pdf_path} ---")
    for mod_name, info in result.items():
        print(f"\n  [{mod_name}]  {info['instance_count']} instances"
              f"  (Cadence template page {info['src_page']})")
        for inst in info["instances"]:
            print(f"    instance {inst['instance']:>3}  →  PDF page {inst['pdf_page']}")

    return result


def analyze_pdf(pdf_path, output_json=None):
    """
    Complete PDF analysis: probe structure + build hierarchy.
    
    Args:
        pdf_path: Path to schematic PDF
        output_json: Output hierarchy file (default: pdf_path with .json)
    """
    import json
    
    if output_json is None:
        output_json = pdf_path.replace(".pdf", "_hierarchy.json")
    
    print(f"\n{'='*60}")
    print(f"ANALYZING PDF: {pdf_path}")
    print(f"{'='*60}")
    
    # Probe structure
    probe_result = probe_pdf_structure(pdf_path)
    
    # Build hierarchy
    hierarchy_result = build_hierarchy(pdf_path)
    
    if hierarchy_result is None:
        print("\nERROR: Could not build hierarchy from PDF.")
        return None
    
    # Save hierarchy
    with open(output_json, "w", encoding="utf-8") as f:
        json.dump(hierarchy_result, f, indent=2, ensure_ascii=False)
    print(f"\n=> Hierarchy saved to: {output_json}")
    
    return hierarchy_result
