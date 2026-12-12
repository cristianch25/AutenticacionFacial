IF OBJECT_ID(N'dbo.Users', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.Users (
        UserId int IDENTITY(1, 1) NOT NULL,
        UserCode nvarchar(50) NOT NULL,
        FullName nvarchar(200) NOT NULL,
        FaceEmbedding varbinary(512) NOT NULL,
        ModelVersion nvarchar(100) NOT NULL,
        AccessAllowed bit NOT NULL CONSTRAINT DF_Users_AccessAllowed DEFAULT (0),
        RegisteredAt datetime2(6) NOT NULL CONSTRAINT DF_Users_RegisteredAt DEFAULT (SYSUTCDATETIME()),
        CONSTRAINT PK_Users PRIMARY KEY (UserId),
        CONSTRAINT UQ_Users_UserCode UNIQUE (UserCode),
        CONSTRAINT CK_Users_FaceEmbeddingSize CHECK (DATALENGTH(FaceEmbedding) = 512),
        CONSTRAINT CK_Users_RequiredText CHECK (
            LEN(LTRIM(UserCode)) > 0 AND LEN(LTRIM(FullName)) > 0 AND LEN(LTRIM(ModelVersion)) > 0
        )
    );
END;
