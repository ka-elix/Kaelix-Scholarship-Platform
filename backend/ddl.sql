-- MySQL 8.0+ (Aiven)

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('student', 'admin') NOT NULL DEFAULT 'student',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS student_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL UNIQUE,
    phone VARCHAR(20) NULL,
    degree_level ENUM('UG', 'PG', 'Diploma', 'PhD') NOT NULL DEFAULT 'UG',
    department VARCHAR(100) NOT NULL,
    year_of_study TINYINT NOT NULL,
    cgpa DECIMAL(4,2) NOT NULL,
    annual_family_income DECIMAL(12,2) NOT NULL,
    category ENUM('General', 'OBC', 'SC', 'ST', 'EWS') NOT NULL DEFAULT 'General',
    gender ENUM('Male', 'Female', 'Other') NOT NULL DEFAULT 'Other',
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_profile_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT chk_year_of_study CHECK (year_of_study BETWEEN 1 AND 6),
    CONSTRAINT chk_cgpa CHECK (cgpa >= 0.00 AND cgpa <= 10.00),
    CONSTRAINT chk_income CHECK (annual_family_income >= 0.00)
);

CREATE TABLE IF NOT EXISTS scholarships (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL UNIQUE,
    provider VARCHAR(120) NOT NULL,
    description TEXT NOT NULL,
    amount DECIMAL(12,2) NOT NULL,
    deadline DATE NOT NULL,
    min_cgpa DECIMAL(4,2) NOT NULL DEFAULT 0.00,
    max_family_income DECIMAL(12,2) NULL,
    eligible_degree ENUM('Any', 'UG', 'PG', 'Diploma', 'PhD') NOT NULL DEFAULT 'Any',
    eligible_department VARCHAR(100) NOT NULL DEFAULT 'Any',
    eligible_category ENUM('Any', 'General', 'OBC', 'SC', 'ST', 'EWS') NOT NULL DEFAULT 'Any',
    eligible_gender ENUM('Any', 'Male', 'Female', 'Other') NOT NULL DEFAULT 'Any',
    required_documents VARCHAR(255) NOT NULL DEFAULT 'Marksheet, Income Certificate',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_by INT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_scholarship_creator FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_amount CHECK (amount > 0.00),
    CONSTRAINT chk_min_cgpa CHECK (min_cgpa >= 0.00 AND min_cgpa <= 10.00),
    CONSTRAINT chk_max_income CHECK (max_family_income IS NULL OR max_family_income >= 0.00)
);

CREATE TABLE IF NOT EXISTS applications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_user_id INT NOT NULL,
    scholarship_id INT NOT NULL,
    statement TEXT NULL,
    match_score DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    status ENUM('Submitted', 'Under Review', 'Approved', 'Rejected') NOT NULL DEFAULT 'Submitted',
    admin_remarks VARCHAR(500) NULL,
    reviewed_by INT NULL,
    applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    reviewed_at TIMESTAMP NULL,
    CONSTRAINT uq_student_scholarship UNIQUE (student_user_id, scholarship_id),
    CONSTRAINT fk_app_student FOREIGN KEY (student_user_id) REFERENCES users(id) ON DELETE CASCADE,
    CONSTRAINT fk_app_scholarship FOREIGN KEY (scholarship_id) REFERENCES scholarships(id) ON DELETE CASCADE,
    CONSTRAINT fk_app_reviewer FOREIGN KEY (reviewed_by) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT chk_match_score CHECK (match_score >= 0.00 AND match_score <= 100.00)
);

CREATE TABLE IF NOT EXISTS application_documents (
    id INT AUTO_INCREMENT PRIMARY KEY,
    application_id INT NOT NULL,
    doc_type VARCHAR(80) NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_doc_application FOREIGN KEY (application_id) REFERENCES applications(id) ON DELETE CASCADE
);