# config.py
class Settings:
    # File paths
    stimgen_file_path = None
    pmf_file_path = None
    sch_file_path = None
    output_path = None    
    # Display options
    pages = None
    display_connections = False
    display_ranges = False
    display_linefile = False  
    alias_enable = None
    # Feature toggles
    enable_links = False 
    # Site configuration
    site1 = None    
    # Console output (for Streamlit)
    console_output = None   
    # Lookup table path (derived from output_path)
    lookup_table_path = None
    #dev only
    combined_list = None
    STIMlineNb = None
    line_number = None
    file_name = None
    #StimTracer
    dcfx_file = None
    dcfx_lookup_table = None
    StimTracer = False
    aliasnotation = False   
    
    def __init__(self):
        pass
    
    def set_lookup_table_path(self):
        """Helper method to set lookup table path based on output_path"""
        if self.output_path:
            import os
            self.lookup_table_path = os.path.join(os.path.dirname(self.output_path), "lookup_table.txt")
    
    def validate(self):
        """Validate that required settings are provided"""
        errors = []
        
        if self.stimgen_file_path is None:
            errors.append("📁 STIM file: Please select your STIM input file")
        if self.sch_file_path is None:
            errors.append("📄 Schematic PDF: Please select your PDF file")
        if self.pages == "":
            errors.append("📋 Pages: Please specify which pages to annotate (e.g 34,35,1-5)")
        if self.site1 is None:
            errors.append("⚙️ Site: Please specify the site number")
        
        if errors:
            raise ValueError("\n".join(errors))

# Create a global settings instance
settings = Settings()