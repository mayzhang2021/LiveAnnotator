
def print_items_list(ui, items_list):
    for i, item in enumerate(items_list):
        ui.update_text_box(f"{item}")