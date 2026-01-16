import xml.etree.ElementTree as ET

def search_pin_map(file_path, items_list):
    tree = ET.parse(file_path)
    root = tree.getroot()
    result = {}
    for item in items_list:
        for pin in root.findall(".//Pin"):
            name = pin.find("Name").text
            if name == item:
                resource_ids = pin.find("ResourceIDs")
                first_resource_id = resource_ids.find("ResourceID").text
                result[item] = f"UPD64_2_FH{first_resource_id}"
    return result