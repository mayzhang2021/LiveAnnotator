import tkinter as tk
from tkinter import filedialog
import LiveAnnotator as LA
import PDFviewer
import PMFtoLookup
import threading
import queue
import os
import time
sysdebug = True
last = False
settletime = 1 #for autorefresh, if TP hasn't made any changes to STIMGEN for 1 sec
class Application(tk.Frame):
    def update_text_box_popup(self, text):
        if not hasattr(self, 'popup_text_box') or not self.popup_text_box.winfo_exists():
            x = self.winfo_rootx() + self.winfo_width()
            y = self.winfo_rooty()# + self.winfo_height()
            self.popup_text_box = tk.Toplevel(self)
            self.popup_text_box.title("Output")
            self.popup_text_box.geometry(f"+{x}+{y}")
            self.popup_text_box_frame = tk.Frame(self.popup_text_box)
            self.popup_text_box_frame.pack(fill=tk.BOTH, expand=True)
            self.popup_text_box_text = tk.Text(self.popup_text_box_frame, height=30, width=70, wrap=tk.NONE)
            self.popup_text_box_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            self.popup_text_box_scrollbar_y = tk.Scrollbar(self.popup_text_box_frame)
            self.popup_text_box_scrollbar_y.pack(side=tk.RIGHT, fill=tk.Y)
            self.popup_text_box_text.config(yscrollcommand=self.popup_text_box_scrollbar_y.set)
            self.popup_text_box_scrollbar_y.config(command=self.popup_text_box_text.yview)
        self.popup_text_box_text.insert(tk.END, text + '\n')
        self.popup_text_box_text.see(tk.END)  # Scroll to the end of the text box
    def update_text_box(self, text):
        if not hasattr(self, 'text_box_frame'):
            self.text_box_frame = tk.Frame(self)
            self.text_box_frame.grid(row=11, column=0, columnspan=3, sticky='nsew')
            self.text_box = tk.Text(self.text_box_frame, height=20, width=60, wrap=tk.NONE, font=("Arial", 8))
            self.text_box.grid(row=0, column=0, sticky='nsew')
            self.scrollbar_y = tk.Scrollbar(self.text_box_frame)
            self.scrollbar_y.grid(row=0, column=1, sticky='ns')
            self.text_box.config(yscrollcommand=self.scrollbar_y.set)
            self.scrollbar_y.config(command=self.text_box.yview)
            self.text_box_frame.grid_rowconfigure(0, weight=1)
            self.text_box_frame.grid_columnconfigure(0, weight=1)
            self.scrollbar_x = tk.Scrollbar(self.text_box_frame, orient=tk.HORIZONTAL)
            self.scrollbar_x.grid(row=1, column=0, sticky='ew')
            self.text_box.config(xscrollcommand=self.scrollbar_x.set)
            self.scrollbar_x.config(command=self.text_box.xview)
        self.text_box.insert(tk.END, text + '\n')
        self.text_box.see(tk.END)
    def show_popup(self, text, width=65, height=10):
        self.popup = tk.Toplevel(self)
        self.popup.title("Help")
        self.text = tk.Text(self.popup, width=width, height=height, wrap=tk.NONE)
        self.text.pack()
        self.text.insert(tk.INSERT, text)

    def check_auto_refresh(self, last):
        if self.auto_refresh_var.get() and last != self.auto_refresh_var.get():
            self.generate_button = tk.Button(self, text="AutoRefresh ON...", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#34c759")
            self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
            last = self.auto_refresh_var.get()
            if not sysdebug: stimgen_file_path = self.stimgen_entry.get()
            else: stimgen_file_path = "C:/Users/a0488620/Documents/VMPrograms/STIM.txt"
            self.check_file_for_changes(stimgen_file_path)
        elif not self.auto_refresh_var.get() and last != self.auto_refresh_var.get():
            self.generate_button = tk.Button(self, text="Generate Annotated Schematic", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#34c759")
            self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
            last = self.auto_refresh_var.get()
            pass
        self.after(100, lambda: self.check_auto_refresh(last = last))  # check every 100ms


    def __init__(self, master=None):
        super().__init__(master)
        self.master = master
        self.master.resizable(True, True)
        self.pack(fill='both', expand=True)
        # self.auto_refresh_thread = threading.Thread(target=self.check_auto_refresh_loop)
        # self.auto_refresh_thread.daemon = True  # so the thread dies when the main thread dies
        # self.auto_refresh_thread.start()
        for i in range(11,12):
            self.grid_rowconfigure(i, weight=1)
        for i in range(3):
            self.grid_columnconfigure(i, weight=1)
        self.create_widgets()
        self.check_auto_refresh(last=False)
        if not sysdebug:
            file_path = self.stimgen_entry.get()
        else:
            file_path = "C:/Users/a0488620/Documents/VMPrograms/STIM.txt"
        if os.path.exists(file_path):
            self.previous_mtime = os.path.getmtime(file_path)
        else:
            self.previous_mtime = 0
        self.ui_call_thread_busy = False

    def create_widgets(self):
        # Input file paths
        self.stimgen_label = tk.Label(self, text="Stimgen file:")
        self.stimgen_label.grid(row=0, column=0, sticky='w', padx=5, pady=5)
        self.stimgen_entry = tk.Entry(self, width=60)
        self.stimgen_entry.grid(row=0, column=1, sticky='ew')
        self.stimgen_button = tk.Button(self, text="Browse", command=self.select_stimgen_file)
        self.stimgen_button.grid(row=0, column=2, sticky='nsew', padx=5, pady=5)

        self.pmf_label = tk.Label(self, text="PMF file:")
        self.pmf_label.grid(row=1, column=0, sticky='w', padx=5, pady=5)
        self.pmf_entry = tk.Entry(self, width=60)
        self.pmf_entry.grid(row=1, column=1, sticky='ew')
        self.pmf_button = tk.Button(self, text="Browse", command=self.select_pmf_file)
        self.pmf_button.grid(row=1, column=2, sticky='nsew', padx=5, pady=5)

        self.sch_label = tk.Label(self, text="SCH PDF file:")
        self.sch_label.grid(row=2, column=0, sticky='w', padx=5, pady=5)
        self.sch_entry = tk.Entry(self, width=60)
        self.sch_entry.grid(row=2, column=1, sticky='ew')
        self.sch_button = tk.Button(self, text="Browse", command=self.select_sch_file)
        self.sch_button.grid(row=2, column=2, sticky='nsew', padx=5, pady=5)

        # Output path
        self.output_label = tk.Label(self, text="Output path:")
        self.output_label.grid(row=3, column=0, sticky='w', padx=5, pady=5)
        self.output_entry = tk.Entry(self, width=60)
        self.output_entry.grid(row=3, column=1, sticky='ew')
        self.output_button = tk.Button(self, text="Browse", command=self.select_output_path)
        self.output_button.grid(row=3, column=2, sticky='nsew', padx=5, pady=5)

        # Optional buttons/checks
        self.stimgen_label = tk.Label(self, text="Additional display options", font=("Arial", 10, "underline"))
        self.stimgen_label.grid(row=4, column=0, columnspan=3, sticky='w', padx=5)# pady=(5, 0))
        #GRID for buttons
        self.row_frame = tk.Frame(self)
        self.row_frame.grid(row=5, column=0, columnspan=4, rowspan=1, sticky='nsew')#sticky='w'))#,sticky='w')
        self.row_frame.grid_columnconfigure(0, weight=1)
        self.row_frame.grid_columnconfigure(1, weight=1)
        self.row_frame.grid_columnconfigure(2, weight=1)
        self.row_frame.grid_columnconfigure(3, weight=1)
        self.display_linefile_var = tk.BooleanVar()
        self.display_linefile_checkbox = tk.Checkbutton(self.row_frame, text="Display line/file info", variable=self.display_linefile_var)
        self.display_linefile_checkbox.grid(row=0, column=2, sticky='w', padx=5)

        self.display_ranges_var = tk.BooleanVar()
        self.display_ranges_checkbox = tk.Checkbutton(self.row_frame, text="Display VIranges", variable=self.display_ranges_var)
        self.display_ranges_checkbox.grid(row=0, column=0, sticky='w')
        
        self.display_connections_var = tk.BooleanVar()
        self.display_connections_checkbox = tk.Checkbutton(self.row_frame, text="Display connections", variable=self.display_connections_var)
        self.display_connections_checkbox.grid(row=0, column=1, sticky='w')
        displayinfo1 = "Note that enabling these might crowd the annotations\n" + "Examples:\n" + "Display line/file info ->  line: 84 in T_Conty_LKG.cpp\n" + "Display VIranges ->  VRange: UPD64_10V, IRange: UPD64_2MA\n" + "Display connections ->  Connection: APU32_PIN_TO_VI\n"
        self.question_button = tk.Button(self.row_frame, text="?", command=lambda: self.show_popup(displayinfo1, 65, 10), font=("Arial", 10, "bold"))
        self.question_button.grid(row=0, column=3, sticky='e', padx=5)#, padx=5, pady=5)

        #GRID for addition options
        self.row_frame2 = tk.Frame(self)
        self.row_frame2.grid(row=6, column=0, columnspan=4, rowspan=3, sticky='nsew')#,sticky='w')
        self.row_frame2.grid_columnconfigure(0, weight=1)
        self.row_frame2.grid_columnconfigure(1, weight=1)
        self.row_frame2.grid_columnconfigure(2, weight=1)
        self.pages_to_annotate_label = tk.Label(self.row_frame2, text="Pages to annotate (e.g 34,35,1-5):")
        displayinfo3 = "Highly recommended limit #of pages. This can help speed up annotation"

        self.pages_to_annotate_label.grid(row=1, column=0, sticky='w', padx=5)#)#, padx=5, pady=5)#, sticky='w', padx=5, pady=5)
        self.pages_to_annotate_entry = tk.Entry(self.row_frame2, width=25)
        self.pages_to_annotate_entry.grid(row=1, column=1, sticky='e')#, sticky='w', padx=5, pady=5)
        self.question_button = tk.Button(self.row_frame2, text="?", command=lambda: self.show_popup(displayinfo3, 75, 10), font=("Arial", 10, "bold"))
        self.question_button.grid(row=1, column=2, sticky='e', padx=5)
        #site info for relays
        self.siteinfo = tk.Label(self.row_frame2, text="Which site on your schematic is MST site1?")
        displayinfo2 = "This will be used to find the relays on your schematic\nFor example if you put 2 and the pinmap name is K17_TX_U2_HSD it will annotate K17_2\n"
        displayinfo2 += "if pinmap name is K2B_CAP, it will annotate K2B_2 and so on...\n"
        displayinfo2 += "This assumes that you are using that naming convention for relays (also will apply for Ebits)\n"
        self.siteinfo.grid(row=2, column=0, columnspan=2, sticky='w', padx=5)#, pady=5)#, sticky='w', padx=5)#, pady=5)
        self.siteinfo_entry = tk.Entry(self.row_frame2, width=3)#, width=5)
        self.siteinfo_entry.grid(row=2, column=1, sticky='e')#, sticky='e')
        self.question_button = tk.Button(self.row_frame2, text="?", command=lambda: self.show_popup(displayinfo2,95,7), font=("Arial", 10, "bold"))
        self.question_button.grid(row=2, column=2, sticky='e', padx=5)#, sticky='e')

        #autorefresh & enable links
        self.auto_refresh_var = tk.BooleanVar()
        self.auto_refresh_checkbox = tk.Checkbutton(self.row_frame2, text="AutoRefresh enable", variable=self.auto_refresh_var)
        self.auto_refresh_checkbox.grid(row=3, column=0, sticky='w', padx=5)#, pady=5)#, sticky='w', padx=5)#, pady=5)
        self.links_var = tk.BooleanVar()
        self.links_var_checkbox = tk.Checkbutton(self.row_frame2, text="Enable links", variable=self.links_var)
        self.links_var_checkbox.grid(row=3, column=0, sticky='e', padx=5)#, pady=5)#, sticky='w', padx=5)#, pady=5)


        displayinfo4 = "AutoRefresh enable: This will automatically check for changes in STIMGEN file \nAnnotations will automatically generate when changes are detected\n"             
        displayinfo4 += "\nEnable links: This will link duplicated nets in the page range specified\n"
        displayinfo4 += "note that this is just for channel nets that are found in stimgen\nEnabling links might significantly slow down the annotations\n"              
        displayinfo4 += "No channel nets will be parsed unless they were called to in program/STIMGEN\n"   
        displayinfo4 += "\nClear STIMGEN: This will clear the STIMGEN file if you want to start fresh\n"
        displayinfo4 += "Not recommended to do this unless you have flushed your program\n"       
        displayinfo4 += "i.e don't click this in the middle of a test or you will lose status\n"  
        self.question_button = tk.Button(self.row_frame2, text="?", command=lambda: self.show_popup(displayinfo4,95,15), font=("Arial", 10, "bold"))
        self.question_button.grid(row=3, column=2, sticky='e', padx=5)#, sticky='e')

        #clear stimgen file button
        self.clear_button = tk.Button(self.row_frame2, text="Clear Stimgen", command=self.clear_stimgen, font=("Arial", 9, "bold"), fg="#000000")
        self.clear_button.grid(row=3, column=1, sticky='e')
        
        #clear stimgen file button
        self.pintracer_button  = tk.Button(self.row_frame2, text="PinTracer", command=self.pintracer, font=("Arial", 9, "bold"), fg="#000000")
        self.pintracer_button .grid(row=3, column=1, sticky='w')
        

        self.generate_button = tk.Button(self, text="Generate Annotated Schematic", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#34c759")
        self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
            

    def select_stimgen_file(self):
        file_path = filedialog.askopenfilename()
        self.stimgen_entry.delete(0, tk.END)
        self.stimgen_entry.insert(0, file_path)

    def select_pmf_file(self):
        file_path = filedialog.askopenfilename()
        self.pmf_entry.delete(0, tk.END)
        self.pmf_entry.insert(0, file_path)

    def select_sch_file(self):
        file_path = filedialog.askopenfilename()
        self.sch_entry.delete(0, tk.END)
        self.sch_entry.insert(0, file_path)

    def select_output_path(self):
        path = filedialog.askdirectory()
        self.output_entry.delete(0, tk.END)
        self.output_entry.insert(0, path)

    def UI_call_thread(self, *args):
        self.ui_call_thread_busy = True
        info1, info2, info3 = LA.UI_call(*args[:-1])
        args[-1].put((info1, info2, info3))
        self.ui_call_thread_busy = False

    def check_queue(self, q):
        try:
            info1, info2, info3 = q.get_nowait()
            self.generate_text.delete(1.0, tk.END)
            self.generate_text.insert(tk.END, "Last line excecuted: " + str(info1) + " in file: " + str(info2))# + "\n" + str(info3))
            self.generate_text.see(tk.END)
            if self.auto_refresh_var.get():
                self.generate_button = tk.Button(self, text="AutoRefresh ON...", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#34c759")
                self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
            else:
                self.generate_button = tk.Button(self, text="Generate Annotated Schematic", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#34c759")
                self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
        except queue.Empty:
            self.after(100, self.check_queue, q)

    def check_file_for_changes(self, stimgen_file_path = None):
        if not sysdebug:
            if self.auto_refresh_var.get():  # assuming autorefresh_var is a BooleanVar
                file_path = self.stimgen_entry.get()
                if os.path.exists(file_path):
                    current_mtime = os.path.getmtime(file_path)
                    if current_mtime != self.previous_mtime:
                        self.previous_mtime = current_mtime
                        start_time = time.time()
                        while(time.time() - current_mtime < 1.5 and time.time() - start_time < 10):
                            current_mtime = os.path.getmtime(file_path) 
                        self.generate_button = tk.Button(self, text="Updating...", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#ffff00")
                        self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
                        self.previous_mtime = current_mtime
                        self.update_text_box("Stim file changed, updating")
                        self.generate_file()
                        #self.after(500, self.generate_file)
                else:
                    print("File not found:", file_path)
            self.after(1000, self.check_file_for_changes)  # check every 1 second
        else:
            #self.update_text_box("checking file for changes...")
            if self.auto_refresh_var.get():  # assuming autorefresh_var is a BooleanVar
                file_path = stimgen_file_path
                if os.path.exists(file_path):
                    current_mtime = os.path.getmtime(file_path)
                    if current_mtime != self.previous_mtime:
                        self.previous_mtime = current_mtime
                        start_time = time.time()
                        while(time.time() - current_mtime < 1.5 and time.time() - start_time < 10):
                            current_mtime = os.path.getmtime(file_path)
                            time.sleep(0.1)                     
                        self.generate_button = tk.Button(self, text="Updating...", command=self.generate_file, font=("Arial", 14, "bold"), fg="#000000", bg="#ffff00")
                        self.generate_button.grid(row=9, column=0, columnspan=3, sticky='nsew', padx=10, pady=10, ipadx=5, ipady=5)
                        self.update_text_box("Stim file changed, updating")
                        self.generate_file()
                        #self.after(500, self.generate_file)
                else:
                    print("File not found:", file_path)
                self.after(1000, lambda: self.check_file_for_changes(stimgen_file_path = stimgen_file_path))  # check every 1 second
                     
    def generate_file(self):
        if self.ui_call_thread_busy:
            return  # don't start a new thread if one is already running
      
                    
        self.update_text_box("####################################################")

        # Get input file paths
        if not sysdebug:
            stimgen_file_path = self.stimgen_entry.get()
            pmf_file_path = self.pmf_entry.get()
            sch_file_path = self.sch_entry.get()
            output_path = self.output_entry.get()
            siteinfo = self.siteinfo_entry.get()
            pages_to_annotate = self.pages_to_annotate_entry.get()
            
        else: #this is dev mode
            stimgen_file_path = "C:/Users/a0488620/Documents/VMPrograms/STIM.txt"
            pmf_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/EB613968.pmf"
            sch_file_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAinput/BQ79616_HIB.pdf"
            output_path = "C:/Users/a0488620/Documents/EmergingTest/Team/AI/SchematicDebug/LAoutput"
            if self.siteinfo_entry.get() != "":
                siteinfo = self.siteinfo_entry.get()
            else:
                    siteinfo = 2
            if self.pages_to_annotate_entry.get() != "":
                pages_to_annotate = self.pages_to_annotate_entry.get()
            else:
                pages_to_annotate = "34,35,36"

        enable_links = self.links_var.get()
        display_connections = self.display_connections_var.get()
        display_ranges = self.display_ranges_var.get()
        display_linefile = self.display_linefile_var.get()

        event = threading.Event()
        def ui_call_thread():
            self.ui_call_thread_busy = True
            info1, info2, info3 = LA.UI_call(self, stimgen_file_path, pmf_file_path, sch_file_path, pages_to_annotate, display_connections, display_ranges, display_linefile, output_path, enable_links, siteinfo)
            q.put((info1, info2, info3))
            self.ui_call_thread_busy = False
            event.set()

        q = queue.Queue()
        thread = threading.Thread(target=ui_call_thread)
        thread.start()
        self.generate_text = tk.Text(self, height = 1, width=60, wrap = tk.NONE, font=("Arial", 10, "bold"))
        self.generate_text.config(xscrollcommand=lambda *args: None)
        self.generate_text.grid(row=10, column=0, columnspan=3, sticky='nsew')
        self.after(100, self.check_queue, q)
        self.after(1000, lambda: self.check_file_for_changes(stimgen_file_path = stimgen_file_path) if event.is_set() else self.after(1000, lambda: self.check_file_for_changes(stimgen_file_path = stimgen_file_path)))

        # if not sysdebug:
        #     self.previous_mtime = os.path.getmtime(self.stimgen_entry.get())
        #     self.check_file_for_changes(stimgen_file_path = stimgen_file_path) 
        # else:
        #     self.previous_mtime = os.path.getmtime(stimgen_file_path)
        #     self.check_file_for_changes(stimgen_file_path = stimgen_file_path)

    def clear_stimgen(self):
              
        
        self.update_text_box("####################################################")

        # Get input file paths
        if not sysdebug:
            stimgen_file_path = self.stimgen_entry.get()
            
        else: #this is dev mode
            stimgen_file_path = "C:/Users/a0488620/Documents/VMPrograms/STIM.txt"

        self.update_text_box("clearing stimgen file...")
        LA.clear_stimgen(stimgen_file_path)
        self.update_text_box("done")
        self.update_text_box("####################################################")

    def pintracer(self):
        import webbrowser
        url = "http://lelvdcketg01.dal.make.ti.com:8502"
        webbrowser.open(url)
root = tk.Tk()
if(sysdebug):
    root.title("Live Annotator (developer mode)")
else:
    root.title("Live Annotator")
app = Application(master=root)
app.mainloop()