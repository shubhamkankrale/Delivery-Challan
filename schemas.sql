-- Consignee table for dropdown
CREATE TABLE IF NOT EXISTS consignees (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    location VARCHAR(200)
);

-- Delivery challan table
CREATE TABLE IF NOT EXISTS delivery_challans (
    id INT AUTO_INCREMENT PRIMARY KEY,
    challan_no VARCHAR(50) UNIQUE NOT NULL,
    challan_date DATE NOT NULL,
    transport_mode VARCHAR(100),
    vehicle_number VARCHAR(50),
    transport_name VARCHAR(200),
    consignee_name VARCHAR(200),
    consignee_location VARCHAR(200),
    gstin VARCHAR(50),
    total_quantity INT,
    total_ass_value DECIMAL(10,2),
    total_tax_amount DECIMAL(10,2),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Delivery challan items table
CREATE TABLE IF NOT EXISTS challan_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    challan_id INT,
    description VARCHAR(200),
    hsn_code VARCHAR(100),
    uom VARCHAR(50),
    quantity INT,
    unit_price DECIMAL(10,2),
    ass_value DECIMAL(10,2),
    tax_percentage INT,
    tax_amount DECIMAL(10,2),
    FOREIGN KEY (challan_id) REFERENCES delivery_challans(id)
);

-- Insert sample consignee
INSERT INTO consignees (name, location) VALUES 
('Mahindra & Mahindra Limited', 'KANDIVALI');


--LIST TABLE
srno	int	NO	PRI		auto_increment
Commidity	varchar(200)	YES			
HSN_code	varchar(100)	YES			
GST_Rate	int	YES			
Rate	int	YES			
UOM	varchar(50)	YES			
