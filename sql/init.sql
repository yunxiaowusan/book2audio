-- ============================================================
-- 【已过时 - 请勿执行】
-- 此脚本的表名、字段名、ID 类型均与实际运行的 ORM 模型不一致。
-- 实际表结构由 Django migrations 和 SQLAlchemy 自动创建。
-- 如需初始化数据库，请使用：
--   cd admin_backend && python manage.py migrate
--
-- ⚠️ 重要：本文件的表名与 Django ORM 实际表名不一致
--    （实际表名为 users_user / orders_order /
--      users_real_name_verification / orders_recharge_record），
--    不能作为建库依据。Django 侧请一律使用：
--      cd admin_backend && python manage.py migrate
--
-- ✅ 例外：下方「支付中台订单表 payment_orders」由支付中台
--    （payment_service）直接读写，不属于 Django ORM，
--    列名与顺序必须与 payment_service/core/payment.py 的
--    _persist_order() 中 INSERT INTO payment_orders (...) 完全一致。
-- ============================================================

-- 创建数据库（如果不存在）
CREATE DATABASE IF NOT EXISTS `novel_tts`
    DEFAULT CHARACTER SET utf8mb4
    DEFAULT COLLATE utf8mb4_unicode_ci;

USE `novel_tts`;

-- ============================================================
-- 1. 用户表
-- ============================================================
CREATE TABLE IF NOT EXISTS `users` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户ID',
    `username` VARCHAR(50) NOT NULL COMMENT '用户名',
    `phone` VARCHAR(20) DEFAULT NULL COMMENT '手机号',
    `email` VARCHAR(100) DEFAULT NULL COMMENT '邮箱',
    `password_hash` VARCHAR(255) NOT NULL COMMENT '密码哈希',
    `nickname` VARCHAR(100) DEFAULT NULL COMMENT '昵称',
    `avatar` VARCHAR(500) DEFAULT NULL COMMENT '头像URL',
    `is_active` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否激活',
    `is_verified` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否实名认证',
    `balance` DECIMAL(12, 2) NOT NULL DEFAULT 0.00 COMMENT '账户余额（元）',
    `vip_level` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT 'VIP等级：0=普通用户',
    `vip_expire_at` DATETIME DEFAULT NULL COMMENT 'VIP到期时间',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    `last_login_at` DATETIME DEFAULT NULL COMMENT '最后登录时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_username` (`username`),
    UNIQUE KEY `uk_phone` (`phone`),
    UNIQUE KEY `uk_email` (`email`),
    INDEX `idx_is_active` (`is_active`),
    INDEX `idx_vip_level` (`vip_level`),
    INDEX `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表';

-- ============================================================
-- 2. 社交认证表
-- ============================================================
CREATE TABLE IF NOT EXISTS `social_auth` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    `provider` VARCHAR(30) NOT NULL COMMENT '社交平台：wechat/alipay/apple',
    `uid` VARCHAR(128) NOT NULL COMMENT '社交平台用户ID',
    `extra_data` JSON DEFAULT NULL COMMENT '额外数据',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_provider_uid` (`provider`, `uid`),
    INDEX `idx_user_id` (`user_id`),
    CONSTRAINT `fk_social_auth_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='社交认证表';

-- ============================================================
-- 3. 实名认证表
-- ============================================================
CREATE TABLE IF NOT EXISTS `real_name_verification` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键ID',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    `real_name` VARCHAR(50) NOT NULL COMMENT '真实姓名',
    `id_card` VARCHAR(18) NOT NULL COMMENT '身份证号',
    `face_image` VARCHAR(500) DEFAULT NULL COMMENT '人脸图片路径',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待审核 1=通过 2=拒绝',
    `verified_at` DATETIME DEFAULT NULL COMMENT '审核时间',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_user_id` (`user_id`),
    INDEX `idx_status` (`status`),
    CONSTRAINT `fk_real_name_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='实名认证表';

-- ============================================================
-- 4. 小说表
-- ============================================================
CREATE TABLE IF NOT EXISTS `novels` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '小说ID',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '上传用户ID',
    `title` VARCHAR(200) NOT NULL COMMENT '小说标题',
    `author` VARCHAR(100) DEFAULT NULL COMMENT '作者',
    `description` TEXT DEFAULT NULL COMMENT '简介',
    `file_path` VARCHAR(500) NOT NULL COMMENT '文件存储路径',
    `chapter_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '章节数量',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待处理 1=处理中 2=已完成 3=失败',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_status` (`status`),
    INDEX `idx_created_at` (`created_at`),
    CONSTRAINT `fk_novels_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='小说表';

-- ============================================================
-- 5. 章节表
-- ============================================================
CREATE TABLE IF NOT EXISTS `chapters` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '章节ID',
    `novel_id` BIGINT UNSIGNED NOT NULL COMMENT '小说ID',
    `chapter_index` INT UNSIGNED NOT NULL COMMENT '章节序号（从0开始）',
    `title` VARCHAR(200) NOT NULL COMMENT '章节标题',
    `content` LONGTEXT NOT NULL COMMENT '章节内容',
    `word_count` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '字数',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待处理 1=已结构化 2=合成中 3=已完成 4=失败',
    `audio_path` VARCHAR(500) DEFAULT NULL COMMENT '音频文件路径',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_novel_chapter` (`novel_id`, `chapter_index`),
    INDEX `idx_status` (`status`),
    CONSTRAINT `fk_chapters_novel` FOREIGN KEY (`novel_id`) REFERENCES `novels` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='章节表';

-- ============================================================
-- 6. 角色表（小说人物）
-- ============================================================
CREATE TABLE IF NOT EXISTS `characters` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '角色ID',
    `novel_id` BIGINT UNSIGNED NOT NULL COMMENT '小说ID',
    `name` VARCHAR(100) NOT NULL COMMENT '角色名称',
    `description` TEXT DEFAULT NULL COMMENT '角色描述',
    `gender` VARCHAR(10) DEFAULT NULL COMMENT '性别：male/female/unknown',
    `voice_id` VARCHAR(100) DEFAULT NULL COMMENT '主音色ID',
    `alternative_voice_id` VARCHAR(100) DEFAULT NULL COMMENT '备选音色ID',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_novel_name` (`novel_id`, `name`),
    INDEX `idx_voice_id` (`voice_id`),
    CONSTRAINT `fk_characters_novel` FOREIGN KEY (`novel_id`) REFERENCES `novels` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='角色表';

-- ============================================================
-- 7. 音色表
-- ============================================================
CREATE TABLE IF NOT EXISTS `voices` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '音色ID',
    `voice_id` VARCHAR(100) NOT NULL COMMENT '音色标识符',
    `name` VARCHAR(100) NOT NULL COMMENT '音色名称',
    `gender` VARCHAR(10) DEFAULT NULL COMMENT '性别：male/female',
    `description` TEXT DEFAULT NULL COMMENT '音色描述',
    `audio_path` VARCHAR(500) DEFAULT NULL COMMENT '参考音频路径',
    `is_system` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否系统音色',
    `user_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '创建用户ID（系统音色为NULL）',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '状态：0=禁用 1=可用',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_voice_id` (`voice_id`),
    INDEX `idx_is_system` (`is_system`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_gender` (`gender`),
    CONSTRAINT `fk_voices_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='音色表';

-- ============================================================
-- 8. 订单表
-- ============================================================
CREATE TABLE IF NOT EXISTS `orders` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '订单ID',
    `order_no` VARCHAR(64) NOT NULL COMMENT '订单号',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    `amount` DECIMAL(12, 2) NOT NULL COMMENT '订单金额（元）',
    `channel` VARCHAR(30) NOT NULL COMMENT '支付渠道：wechat/alipay/apple/balance',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待支付 1=已支付 2=已取消 3=已退款 4=已过期',
    `product_type` VARCHAR(30) NOT NULL COMMENT '商品类型：vip/recharge/consumption',
    `product_id` VARCHAR(100) DEFAULT NULL COMMENT '商品ID',
    `description` VARCHAR(500) DEFAULT NULL COMMENT '订单描述',
    `extra_data` JSON DEFAULT NULL COMMENT '额外数据',
    `paid_at` DATETIME DEFAULT NULL COMMENT '支付时间',
    `expired_at` DATETIME DEFAULT NULL COMMENT '过期时间',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_order_no` (`order_no`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_status` (`status`),
    INDEX `idx_channel` (`channel`),
    INDEX `idx_product_type` (`product_type`),
    INDEX `idx_created_at` (`created_at`),
    CONSTRAINT `fk_orders_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='订单表';

-- ============================================================
-- 9. 消费记录表
-- ============================================================
CREATE TABLE IF NOT EXISTS `consumption_records` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '记录ID',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    `novel_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '小说ID',
    `chapter_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '章节ID',
    `amount` DECIMAL(12, 2) NOT NULL COMMENT '消费金额（元）',
    `type` VARCHAR(30) NOT NULL COMMENT '消费类型：chapter_synthesis/full_novel',
    `description` VARCHAR(500) DEFAULT NULL COMMENT '消费描述',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_novel_id` (`novel_id`),
    INDEX `idx_chapter_id` (`chapter_id`),
    INDEX `idx_type` (`type`),
    INDEX `idx_created_at` (`created_at`),
    CONSTRAINT `fk_consumption_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_consumption_novel` FOREIGN KEY (`novel_id`) REFERENCES `novels` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_consumption_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `chapters` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='消费记录表';

-- ============================================================
-- 10. 充值记录表
-- ============================================================
CREATE TABLE IF NOT EXISTS `recharge_records` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '记录ID',
    `user_id` BIGINT UNSIGNED NOT NULL COMMENT '用户ID',
    `order_no` VARCHAR(64) NOT NULL COMMENT '订单号',
    `amount` DECIMAL(12, 2) NOT NULL COMMENT '充值金额（元）',
    `channel` VARCHAR(30) NOT NULL COMMENT '充值渠道：wechat/alipay/apple',
    `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '状态：0=待处理 1=成功 2=失败',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_order_no` (`order_no`),
    INDEX `idx_status` (`status`),
    INDEX `idx_created_at` (`created_at`),
    CONSTRAINT `fk_recharge_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='充值记录表';

-- ============================================================
-- 11. 角色表（系统角色/权限）
-- ============================================================
CREATE TABLE IF NOT EXISTS `roles` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '角色ID',
    `name` VARCHAR(50) NOT NULL COMMENT '角色名称',
    `description` VARCHAR(200) DEFAULT NULL COMMENT '角色描述',
    `permissions` JSON NOT NULL COMMENT '权限列表（JSON数组）',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_name` (`name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='系统角色表';

-- ============================================================
-- 12. 管理员表
-- ============================================================
CREATE TABLE IF NOT EXISTS `admins` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '管理员ID',
    `username` VARCHAR(50) NOT NULL COMMENT '用户名',
    `password_hash` VARCHAR(255) NOT NULL COMMENT '密码哈希',
    `nickname` VARCHAR(100) DEFAULT NULL COMMENT '昵称',
    `is_active` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '是否激活',
    `is_superuser` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '是否超级管理员',
    `role_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '角色ID',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `last_login_at` DATETIME DEFAULT NULL COMMENT '最后登录时间',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uk_username` (`username`),
    INDEX `idx_is_active` (`is_active`),
    INDEX `idx_role_id` (`role_id`),
    CONSTRAINT `fk_admins_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='管理员表';

-- ============================================================
-- 13. 操作日志表
-- ============================================================
CREATE TABLE IF NOT EXISTS `operation_logs` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '日志ID',
    `user_id` BIGINT UNSIGNED DEFAULT NULL COMMENT '用户ID',
    `username` VARCHAR(50) DEFAULT NULL COMMENT '用户名',
    `ip` VARCHAR(50) DEFAULT NULL COMMENT 'IP地址',
    `method` VARCHAR(10) NOT NULL COMMENT '请求方法',
    `path` VARCHAR(500) NOT NULL COMMENT '请求路径',
    `body` TEXT DEFAULT NULL COMMENT '请求体',
    `status_code` INT UNSIGNED DEFAULT NULL COMMENT '响应状态码',
    `response` TEXT DEFAULT NULL COMMENT '响应内容',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    PRIMARY KEY (`id`),
    INDEX `idx_user_id` (`user_id`),
    INDEX `idx_username` (`username`),
    INDEX `idx_method` (`method`),
    INDEX `idx_created_at` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='操作日志表';

-- ============================================================
-- 支付中台订单表（payment_service 直接读写，非 Django ORM）
-- 列名与顺序对应 payment_service/core/payment.py 的 _persist_order()
-- ============================================================
CREATE TABLE IF NOT EXISTS `payment_orders` (
    `pay_order_id` VARCHAR(32) NOT NULL COMMENT '支付订单号',
    `mch_no` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '商户号',
    `app_id` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '应用ID',
    `mch_order_no` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '商户订单号',
    `channel_code` VARCHAR(16) NOT NULL DEFAULT '' COMMENT '支付渠道编码',
    `way_code` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '支付方式编码',
    `amount` INT NOT NULL DEFAULT 0 COMMENT '支付金额（分）',
    `currency` VARCHAR(8) NOT NULL DEFAULT 'CNY' COMMENT '货币类型',
    `subject` VARCHAR(255) NOT NULL DEFAULT '' COMMENT '商品标题',
    `body` VARCHAR(500) DEFAULT NULL COMMENT '商品描述',
    `notify_url` VARCHAR(500) NOT NULL DEFAULT '' COMMENT '异步通知地址',
    `return_url` VARCHAR(500) DEFAULT NULL COMMENT '同步跳转地址',
    `client_ip` VARCHAR(64) DEFAULT NULL COMMENT '客户端IP',
    `status` VARCHAR(16) NOT NULL DEFAULT 'CREATED' COMMENT '订单状态',
    `channel_extra` TEXT COMMENT '渠道扩展参数（JSON）',
    `expire_time` DATETIME DEFAULT NULL COMMENT '过期时间',
    `create_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
    `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
    PRIMARY KEY (`pay_order_id`),
    UNIQUE KEY `uk_mch_order_no` (`mch_order_no`),
    KEY `idx_channel_code` (`channel_code`),
    KEY `idx_status` (`status`),
    KEY `idx_create_time` (`create_time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='支付中台订单表';

-- ============================================================
-- 初始数据
-- ============================================================

-- 插入默认角色
INSERT INTO `roles` (`name`, `description`, `permissions`) VALUES
('超级管理员', '拥有系统所有权限', '["*"]'),
('运营管理员', '运营管理权限', '["novel:read", "novel:write", "user:read", "order:read", "voice:read", "voice:write", "log:read"]'),
('内容审核员', '内容审核权限', '["novel:read", "novel:review", "user:read", "log:read"]'),
('客服专员', '客服权限', '["user:read", "order:read", "consumption:read", "recharge:read"]');

-- 插入超级管理员（密码：123456，使用 bcrypt 加密）
-- 注意：实际部署时应修改密码，此为开发环境默认密码
-- 密码哈希值：123456 的 bcrypt 哈希
INSERT INTO `admins` (`username`, `password_hash`, `nickname`, `is_active`, `is_superuser`, `role_id`) VALUES
('admin', '$2b$12$LJ3m4ys3Lg2mYODBXRqOn.1HnNEOxrASJdRFKoGZKz8NXcqwKq7aC', '超级管理员', 1, 1, 1);

-- 插入默认系统音色（示例数据，实际音色从 zhongzi 目录加载）
INSERT INTO `voices` (`voice_id`, `name`, `gender`, `description`, `is_system`, `status`) VALUES
('audiobook_male_1', '有声书男声1', 'male', '标准有声书旁白男声', 1, 1),
('audiobook_female_1', '有声书女声1', 'female', '标准有声书旁白女声', 1, 1);

-- ============================================================
-- 完成
-- ============================================================
SELECT '数据库初始化完成！' AS message;
