IF DB_ID(N'FaceVideoDB') IS NULL
BEGIN
    CREATE DATABASE FaceVideoDB;
END;
GO

USE FaceVideoDB;
GO

IF OBJECT_ID(N'dbo.matches', N'U') IS NOT NULL DROP TABLE dbo.matches;
IF OBJECT_ID(N'dbo.analyses', N'U') IS NOT NULL DROP TABLE dbo.analyses;
IF OBJECT_ID(N'dbo.reference_images', N'U') IS NOT NULL DROP TABLE dbo.reference_images;
IF OBJECT_ID(N'dbo.people', N'U') IS NOT NULL DROP TABLE dbo.people;
IF OBJECT_ID(N'dbo.app_users', N'U') IS NOT NULL DROP TABLE dbo.app_users;
GO

CREATE TABLE dbo.app_users (
    id INT IDENTITY(1,1) PRIMARY KEY,
    username NVARCHAR(80) NOT NULL UNIQUE,
    password_hash NVARCHAR(64) NOT NULL,
    display_name NVARCHAR(160) NOT NULL,
    user_key NVARCHAR(80) NOT NULL DEFAULT N'admin',
    is_active BIT NOT NULL DEFAULT 1,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

INSERT INTO dbo.app_users (username, password_hash, display_name, user_key)
VALUES (
    N'admin',
    LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'admin123'), 2)),
    N'Administrador',
    N'admin'
);
GO

CREATE TABLE dbo.people (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_key NVARCHAR(80) NOT NULL DEFAULT N'admin',
    person_identifier NVARCHAR(80) NULL,
    name NVARCHAR(160) NOT NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE dbo.reference_images (
    id INT IDENTITY(1,1) PRIMARY KEY,
    person_id INT NOT NULL,
    original_filename NVARCHAR(260) NOT NULL,
    stored_path NVARCHAR(800) NOT NULL,
    embedding NVARCHAR(MAX) NOT NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_reference_images_people
        FOREIGN KEY (person_id) REFERENCES dbo.people(id)
);
GO

CREATE TABLE dbo.analyses (
    id INT IDENTITY(1,1) PRIMARY KEY,
    user_key NVARCHAR(80) NOT NULL DEFAULT N'admin',
    source_name NVARCHAR(260) NULL,
    frames_checked INT NOT NULL DEFAULT 0,
    matches_found INT NOT NULL DEFAULT 0,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
);
GO

CREATE TABLE dbo.matches (
    id INT IDENTITY(1,1) PRIMARY KEY,
    analysis_id INT NOT NULL,
    person_id INT NOT NULL,
    reference_image_id INT NOT NULL,
    frame_name NVARCHAR(260) NOT NULL,
    frame_index INT NULL,
    distance FLOAT NOT NULL,
    threshold FLOAT NOT NULL,
    created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME(),
    CONSTRAINT FK_matches_analyses
        FOREIGN KEY (analysis_id) REFERENCES dbo.analyses(id),
    CONSTRAINT FK_matches_people
        FOREIGN KEY (person_id) REFERENCES dbo.people(id),
    CONSTRAINT FK_matches_reference_images
        FOREIGN KEY (reference_image_id) REFERENCES dbo.reference_images(id)
);
GO
