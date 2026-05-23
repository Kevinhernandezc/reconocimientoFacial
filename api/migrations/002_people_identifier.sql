USE FaceVideoDB;
GO

IF COL_LENGTH(N'dbo.people', N'person_identifier') IS NULL
BEGIN
    ALTER TABLE dbo.people
    ADD person_identifier NVARCHAR(80) NULL;
END;
GO
