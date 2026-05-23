USE FaceVideoDB;
GO

IF OBJECT_ID(N'dbo.app_users', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.app_users (
        id INT IDENTITY(1,1) PRIMARY KEY,
        username NVARCHAR(80) NOT NULL UNIQUE,
        password_hash NVARCHAR(64) NOT NULL,
        display_name NVARCHAR(160) NOT NULL,
        user_key NVARCHAR(80) NOT NULL DEFAULT N'admin',
        is_active BIT NOT NULL DEFAULT 1,
        created_at DATETIME2 NOT NULL DEFAULT SYSUTCDATETIME()
    );
END;
GO

IF NOT EXISTS (SELECT 1 FROM dbo.app_users WHERE username = N'admin')
BEGIN
    INSERT INTO dbo.app_users (username, password_hash, display_name, user_key)
    VALUES (
        N'admin',
        LOWER(CONVERT(VARCHAR(64), HASHBYTES('SHA2_256', 'admin123'), 2)),
        N'Administrador',
        N'admin'
    );
END;
GO
