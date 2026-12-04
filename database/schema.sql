-- =====================================================================
--  SCHEMA CƠ SỞ DỮ LIỆU HỆ THỐNG THI TRẮC NGHIỆM TRỰC TUYẾN DAU
--  Hệ quản trị CSDL: MySQL 8.0+ (UTF8MB4)
--  Phân hệ nền tảng (Core, Xác thực, Phân quyền 7 tác nhân, Quản trị mạng)
-- =====================================================================

CREATE DATABASE IF NOT EXISTS `tracnghiem_dau`
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE `tracnghiem_dau`;

-- 1. Bảng vai trò (7 nhóm tác nhân của hệ thống)
CREATE TABLE IF NOT EXISTS `roles` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(20) NOT NULL COMMENT 'ADMIN, CTSV, DAOTAO, KHOA, KHAOTHI, COITHI, SINHVIEN',
    `name` VARCHAR(100) NOT NULL,
    `description` VARCHAR(255) DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_roles_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Bảng tài khoản người dùng (dùng chung cho cả 7 tác nhân)
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `username` VARCHAR(50) NOT NULL,
    `password_hash` VARCHAR(255) NOT NULL,
    `full_name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(100) DEFAULT NULL,
    `phone` VARCHAR(20) DEFAULT NULL,
    `role_id` INT NOT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `must_change_password` TINYINT(1) NOT NULL DEFAULT 0,
    `last_login_at` DATETIME DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_users_username` (`username`),
    KEY `ix_users_role_id` (`role_id`),
    CONSTRAINT `fk_users_role` FOREIGN KEY (`role_id`) REFERENCES `roles` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Bảng phiên đăng nhập (chặn trùng phiên song song & gắn kết nối Socket)
CREATE TABLE IF NOT EXISTS `user_sessions` (
    `id` VARCHAR(36) NOT NULL,
    `user_id` INT NOT NULL,
    `ip_address` VARCHAR(64) DEFAULT NULL,
    `client_info` VARCHAR(255) DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `last_activity_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `expires_at` DATETIME NOT NULL,
    `revoked_at` DATETIME DEFAULT NULL,
    `revoke_reason` VARCHAR(255) DEFAULT NULL,
    `socket_connection_id` VARCHAR(36) DEFAULT NULL,
    PRIMARY KEY (`id`),
    KEY `ix_user_sessions_user_id` (`user_id`),
    CONSTRAINT `fk_sessions_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Bảng cấu hình hệ thống (lưu IP/Port REST API & Socket Server)
CREATE TABLE IF NOT EXISTS `system_configs` (
    `config_key` VARCHAR(64) NOT NULL,
    `config_value` TEXT DEFAULT NULL,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`config_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Bảng ca thi / phòng thi trực tuyến
CREATE TABLE IF NOT EXISTS `exam_sessions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_code` VARCHAR(40) NOT NULL,
    `exam_name` VARCHAR(150) NOT NULL,
    `subject_code` VARCHAR(30) NOT NULL,
    `subject_name` VARCHAR(150) NOT NULL,
    `exam_date` VARCHAR(20) NOT NULL,
    `start_time_str` VARCHAR(10) NOT NULL,
    `end_time_str` VARCHAR(10) NOT NULL,
    `duration_minutes` INT NOT NULL DEFAULT 45,
    `room_name` VARCHAR(60) NOT NULL,
    `proctor_id` INT DEFAULT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'WAITING',
    `exam_released` TINYINT(1) NOT NULL DEFAULT 0,
    `started_at` DATETIME DEFAULT NULL,
    `ended_at` DATETIME DEFAULT NULL,
    `extra_minutes` INT NOT NULL DEFAULT 0,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_exam_sessions_code` (`exam_code`),
    CONSTRAINT `fk_exam_sessions_proctor` FOREIGN KEY (`proctor_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Bảng câu hỏi trong đề thi của ca thi
CREATE TABLE IF NOT EXISTS `exam_questions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_session_id` INT NOT NULL,
    `order_index` INT NOT NULL DEFAULT 1,
    `question_type` VARCHAR(30) NOT NULL DEFAULT 'SINGLE_CHOICE',
    `difficulty` VARCHAR(20) NOT NULL DEFAULT 'TB',
    `content` TEXT NOT NULL,
    `options_json` TEXT DEFAULT NULL,
    `correct_answer_json` TEXT NOT NULL,
    `points` DOUBLE NOT NULL DEFAULT 1.0,
    PRIMARY KEY (`id`),
    KEY `ix_exam_questions_session` (`exam_session_id`),
    CONSTRAINT `fk_exam_questions_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Bảng thí sinh trong ca thi
CREATE TABLE IF NOT EXISTS `exam_candidates` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_session_id` INT NOT NULL,
    `student_id` INT NOT NULL,
    `status` VARCHAR(30) NOT NULL DEFAULT 'WAITING',
    `attendance` VARCHAR(20) NOT NULL DEFAULT 'PRESENT',
    `is_online` TINYINT(1) NOT NULL DEFAULT 0,
    `answered_count` INT NOT NULL DEFAULT 0,
    `total_questions` INT NOT NULL DEFAULT 0,
    `extra_minutes` INT NOT NULL DEFAULT 0,
    `started_at` DATETIME DEFAULT NULL,
    `submitted_at` DATETIME DEFAULT NULL,
    `last_heartbeat_at` DATETIME DEFAULT NULL,
    `score` DOUBLE DEFAULT NULL,
    `max_score` DOUBLE NOT NULL DEFAULT 10.0,
    `correct_count` INT NOT NULL DEFAULT 0,
    PRIMARY KEY (`id`),
    KEY `ix_exam_candidates_session` (`exam_session_id`),
    KEY `ix_exam_candidates_student` (`student_id`),
    CONSTRAINT `fk_exam_candidates_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_exam_candidates_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. Bảng đáp án thí sinh (Auto-save & Khôi phục)
CREATE TABLE IF NOT EXISTS `student_answers` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `candidate_id` INT NOT NULL,
    `question_id` INT NOT NULL,
    `selected_answer_json` TEXT DEFAULT NULL,
    `is_flagged` TINYINT(1) NOT NULL DEFAULT 0,
    `is_correct` TINYINT(1) DEFAULT NULL,
    `earned_points` DOUBLE NOT NULL DEFAULT 0.0,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_student_answers_candidate` (`candidate_id`),
    CONSTRAINT `fk_student_answers_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `exam_candidates` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_student_answers_question` FOREIGN KEY (`question_id`) REFERENCES `exam_questions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Bảng lịch sử chọn đáp án
CREATE TABLE IF NOT EXISTS `answer_histories` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `candidate_id` INT NOT NULL,
    `question_id` INT NOT NULL,
    `selected_answer_json` TEXT DEFAULT NULL,
    `is_flagged` TINYINT(1) NOT NULL DEFAULT 0,
    `action_type` VARCHAR(20) NOT NULL DEFAULT 'AUTOSAVE',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_answer_histories_candidate` (`candidate_id`),
    CONSTRAINT `fk_answer_histories_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `exam_candidates` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_answer_histories_question` FOREIGN KEY (`question_id`) REFERENCES `exam_questions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Bảng yêu cầu xin kết nối lại (Reconnect)
CREATE TABLE IF NOT EXISTS `reconnect_requests` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `candidate_id` INT NOT NULL,
    `exam_session_id` INT NOT NULL,
    `student_id` INT NOT NULL,
    `reason` VARCHAR(255) NOT NULL DEFAULT 'Mất kết nối mạng đột ngột',
    `status` VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    `review_note` VARCHAR(255) DEFAULT NULL,
    `reviewed_by` INT DEFAULT NULL,
    `reviewed_at` DATETIME DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_reconnect_requests_session` (`exam_session_id`),
    CONSTRAINT `fk_reconnect_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `exam_candidates` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_reconnect_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_reconnect_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Bảng biên bản vi phạm quy chế thi
CREATE TABLE IF NOT EXISTS `exam_violations` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_session_id` INT NOT NULL,
    `student_id` INT NOT NULL,
    `proctor_id` INT NOT NULL,
    `violation_type` VARCHAR(100) NOT NULL,
    `description` TEXT NOT NULL,
    `action_taken` VARCHAR(30) NOT NULL DEFAULT 'WARNING',
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_exam_violations_session` (`exam_session_id`),
    CONSTRAINT `fk_violations_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_violations_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_violations_proctor` FOREIGN KEY (`proctor_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. Bảng thông báo từ Cán bộ coi thi
CREATE TABLE IF NOT EXISTS `exam_notifications` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_session_id` INT NOT NULL,
    `sender_id` INT NOT NULL,
    `title` VARCHAR(120) NOT NULL DEFAULT 'Thông báo từ Cán bộ coi thi',
    `message` TEXT NOT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    KEY `ix_exam_notifications_session` (`exam_session_id`),
    CONSTRAINT `fk_notifications_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_notifications_sender` FOREIGN KEY (`sender_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. Bảng khóa đào tạo (Phòng CTSV - 2.1)
CREATE TABLE IF NOT EXISTS `cohorts` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(20) NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `start_year` INT NOT NULL DEFAULT 2022,
    `end_year` INT NOT NULL DEFAULT 2026,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_cohorts_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. Bảng ngành đào tạo (Phòng CTSV - 2.1)
CREATE TABLE IF NOT EXISTS `majors` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(20) NOT NULL,
    `name` VARCHAR(120) NOT NULL,
    `faculty_name` VARCHAR(120) DEFAULT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_majors_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. Bảng lớp sinh hoạt (Phòng CTSV - 2.1)
CREATE TABLE IF NOT EXISTS `student_classes` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(30) NOT NULL,
    `name` VARCHAR(120) NOT NULL,
    `cohort_id` INT NOT NULL,
    `major_id` INT NOT NULL,
    `advisor_name` VARCHAR(100) DEFAULT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_student_classes_code` (`code`),
    KEY `ix_student_classes_cohort` (`cohort_id`),
    KEY `ix_student_classes_major` (`major_id`),
    CONSTRAINT `fk_student_classes_cohort` FOREIGN KEY (`cohort_id`) REFERENCES `cohorts` (`id`),
    CONSTRAINT `fk_student_classes_major` FOREIGN KEY (`major_id`) REFERENCES `majors` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. Bảng hồ sơ & trạng thái học tập sinh viên (Phòng CTSV - 2.1.1)
CREATE TABLE IF NOT EXISTS `student_profiles` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `user_id` INT NOT NULL,
    `student_code` VARCHAR(30) NOT NULL,
    `class_id` INT DEFAULT NULL,
    `date_of_birth` VARCHAR(20) DEFAULT NULL,
    `gender` VARCHAR(10) DEFAULT NULL,
    `study_status` VARCHAR(20) NOT NULL DEFAULT 'DANG_HOC',
    `note` TEXT DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_student_profiles_user` (`user_id`),
    UNIQUE KEY `uq_student_profiles_code` (`student_code`),
    KEY `ix_student_profiles_class` (`class_id`),
    KEY `ix_student_profiles_status` (`study_status`),
    CONSTRAINT `fk_student_profiles_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_student_profiles_class` FOREIGN KEY (`class_id`) REFERENCES `student_classes` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 17. Bảng đăng ký học phần, điểm quá trình & học phí (Phòng Đào tạo - 3.2.1)
CREATE TABLE IF NOT EXISTS `course_enrollments` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `student_id` INT NOT NULL,
    `semester` VARCHAR(30) NOT NULL,
    `subject_code` VARCHAR(30) NOT NULL,
    `subject_name` VARCHAR(150) NOT NULL,
    `credits` INT NOT NULL DEFAULT 3,
    `is_registered` TINYINT(1) NOT NULL DEFAULT 1,
    `process_score` DOUBLE DEFAULT NULL,
    `tuition_paid` TINYINT(1) NOT NULL DEFAULT 1,
    `is_eligible` TINYINT(1) DEFAULT NULL,
    `ineligible_reasons` TEXT DEFAULT NULL,
    `eligibility_checked_at` DATETIME DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_enrollment_student_sem_sub` (`student_id`, `semester`, `subject_code`),
    KEY `ix_course_enrollments_student` (`student_id`),
    KEY `ix_course_enrollments_subject` (`subject_code`),
    CONSTRAINT `fk_course_enrollments_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 18. Bảng đợt thi / kỳ thi (Phòng Đào tạo - 3.3)
CREATE TABLE IF NOT EXISTS `exam_periods` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `period_code` VARCHAR(40) NOT NULL,
    `period_name` VARCHAR(150) NOT NULL,
    `semester` VARCHAR(30) NOT NULL,
    `exam_type` VARCHAR(20) NOT NULL DEFAULT 'GIUA_KY',
    `start_date` VARCHAR(20) DEFAULT NULL,
    `end_date` VARCHAR(20) DEFAULT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'OPEN',
    `description` TEXT DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_exam_periods_code` (`period_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 19. Bảng danh sách dự thi chính thức (Phòng Đào tạo - 3.3.1 & 3.4.1)
CREATE TABLE IF NOT EXISTS `exam_eligibility_lists` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `list_code` VARCHAR(50) NOT NULL,
    `title` VARCHAR(180) NOT NULL,
    `exam_period_id` INT NOT NULL,
    `subject_code` VARCHAR(30) NOT NULL,
    `subject_name` VARCHAR(150) NOT NULL,
    `exam_session_id` INT DEFAULT NULL,
    `status` VARCHAR(20) NOT NULL DEFAULT 'DRAFT',
    `note` TEXT DEFAULT NULL,
    `created_by` INT DEFAULT NULL,
    `confirmed_by` INT DEFAULT NULL,
    `confirmed_at` DATETIME DEFAULT NULL,
    `locked_by` INT DEFAULT NULL,
    `locked_at` DATETIME DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_eligibility_lists_code` (`list_code`),
    KEY `ix_eligibility_lists_period` (`exam_period_id`),
    KEY `ix_eligibility_lists_subject` (`subject_code`),
    CONSTRAINT `fk_eligibility_lists_period` FOREIGN KEY (`exam_period_id`) REFERENCES `exam_periods` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_eligibility_lists_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_eligibility_lists_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`),
    CONSTRAINT `fk_eligibility_lists_confirmer` FOREIGN KEY (`confirmed_by`) REFERENCES `users` (`id`),
    CONSTRAINT `fk_eligibility_lists_locker` FOREIGN KEY (`locked_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 20. Bảng chi tiết sinh viên trong danh sách dự thi (Phòng Đào tạo - 3.3.1)
CREATE TABLE IF NOT EXISTS `exam_eligibility_items` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `eligibility_list_id` INT NOT NULL,
    `student_id` INT NOT NULL,
    `exam_session_id` INT DEFAULT NULL,
    `enrollment_id` INT DEFAULT NULL,
    `eligibility_status` VARCHAR(30) NOT NULL DEFAULT 'ELIGIBLE',
    `study_status_snapshot` VARCHAR(20) DEFAULT NULL,
    `process_score_snapshot` DOUBLE DEFAULT NULL,
    `tuition_paid_snapshot` TINYINT(1) DEFAULT NULL,
    `is_registered_snapshot` TINYINT(1) DEFAULT NULL,
    `note` VARCHAR(255) DEFAULT NULL,
    `added_by` INT DEFAULT NULL,
    `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_eligibility_list_student` (`eligibility_list_id`, `student_id`),
    KEY `ix_eligibility_items_list` (`eligibility_list_id`),
    KEY `ix_eligibility_items_student` (`student_id`),
    CONSTRAINT `fk_eligibility_items_list` FOREIGN KEY (`eligibility_list_id`) REFERENCES `exam_eligibility_lists` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_eligibility_items_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_eligibility_items_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_eligibility_items_enrollment` FOREIGN KEY (`enrollment_id`) REFERENCES `course_enrollments` (`id`) ON DELETE SET NULL,
    CONSTRAINT `fk_eligibility_items_added_by` FOREIGN KEY (`added_by`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 21. Học phần / môn học (Khoa - 4.1)
CREATE TABLE IF NOT EXISTS `subjects` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `code` VARCHAR(30) NOT NULL,
    `name` VARCHAR(200) NOT NULL,
    `credits` INT NOT NULL,
    `exam_duration_minutes` INT NOT NULL,
    `description` TEXT DEFAULT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_subjects_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 22. Chương kiến thức (Khoa - 4.2)
CREATE TABLE IF NOT EXISTS `knowledge_chapters` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `subject_id` INT NOT NULL,
    `name` VARCHAR(200) NOT NULL,
    `description` TEXT DEFAULT NULL,
    `sort_order` INT NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    KEY `ix_chapters_subject_id` (`subject_id`),
    CONSTRAINT `fk_chapters_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 23. Ngân hàng câu hỏi 7 dạng (Khoa - 4.3)
CREATE TABLE IF NOT EXISTS `questions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `subject_id` INT NOT NULL,
    `chapter_id` INT NOT NULL,
    `question_type` VARCHAR(30) NOT NULL,
    `difficulty` VARCHAR(10) NOT NULL,
    `content` TEXT NOT NULL,
    `options` JSON DEFAULT NULL,
    `answer` JSON DEFAULT NULL,
    `explanation` TEXT DEFAULT NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    `created_by` INT DEFAULT NULL,
    PRIMARY KEY (`id`),
    KEY `ix_questions_subject_id` (`subject_id`),
    KEY `ix_questions_chapter_id` (`chapter_id`),
    CONSTRAINT `fk_questions_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_questions_chapter` FOREIGN KEY (`chapter_id`) REFERENCES `knowledge_chapters` (`id`) ON DELETE RESTRICT,
    CONSTRAINT `fk_questions_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 24. Ma trận câu hỏi của học phần (Khoa - 4.3.3)
CREATE TABLE IF NOT EXISTS `question_matrices` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `subject_id` INT NOT NULL,
    `name` VARCHAR(200) NOT NULL,
    `description` TEXT DEFAULT NULL,
    `matrix` JSON NOT NULL,
    PRIMARY KEY (`id`),
    KEY `ix_matrices_subject_id` (`subject_id`),
    CONSTRAINT `fk_matrices_subject` FOREIGN KEY (`subject_id`) REFERENCES `subjects` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
-- 25. Liên kết ca thi với kỳ thi (Phòng Khảo thí - 5.1, 5.4)
CREATE TABLE IF NOT EXISTS `exam_period_sessions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `period_id` INT NOT NULL,
    `exam_session_id` INT NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_period_session_exam` (`exam_session_id`),
    CONSTRAINT `fk_period_session_period` FOREIGN KEY (`period_id`) REFERENCES `exam_periods` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_period_session_exam` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 26. Phòng thi trực tuyến và ca thi được xếp vào phòng (Phòng Khảo thí - 5.2, 5.3)
CREATE TABLE IF NOT EXISTS `exam_rooms` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `room_code` VARCHAR(40) NOT NULL,
    `room_name` VARCHAR(60) NOT NULL,
    `capacity` INT NOT NULL,
    `is_online` TINYINT(1) NOT NULL DEFAULT 1,
    `status` VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_exam_rooms_code` (`room_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `exam_room_sessions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `room_id` INT NOT NULL,
    `exam_session_id` INT NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_room_session_exam` (`exam_session_id`),
    CONSTRAINT `fk_room_session_room` FOREIGN KEY (`room_id`) REFERENCES `exam_rooms` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_room_session_exam` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 27. Kho câu hỏi & quy tắc ma trận sinh đề ca thi (Phòng Khảo thí - 5.5)
CREATE TABLE IF NOT EXISTS `question_bank` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `subject_code` VARCHAR(30) NOT NULL,
    `question_type` VARCHAR(30) NOT NULL DEFAULT 'SINGLE_CHOICE',
    `difficulty` VARCHAR(20) NOT NULL DEFAULT 'TB',
    `content` TEXT NOT NULL,
    `options_json` TEXT DEFAULT NULL,
    `correct_answer_json` TEXT NOT NULL,
    `points` DOUBLE NOT NULL DEFAULT 1.0,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    KEY `ix_question_bank_subject_code` (`subject_code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `exam_matrix_rules` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `exam_session_id` INT NOT NULL,
    `question_type` VARCHAR(30) NOT NULL,
    `difficulty` VARCHAR(20) NOT NULL,
    `question_count` INT NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_exam_matrix_rule` (`exam_session_id`, `question_type`, `difficulty`),
    CONSTRAINT `fk_exam_matrix_session` FOREIGN KEY (`exam_session_id`) REFERENCES `exam_sessions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `exam_eligibility` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `student_id` INT NOT NULL,
    `subject_code` VARCHAR(30) NOT NULL,
    `is_eligible` TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_exam_eligibility_student_subject` (`student_id`, `subject_code`),
    KEY `ix_exam_eligibility_subject_code` (`subject_code`),
    CONSTRAINT `fk_exam_eligibility_student` FOREIGN KEY (`student_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 28. Mã đề riêng và thứ tự câu/đáp án đã trộn của từng thí sinh (Phòng Khảo thí - 5.5.2)
CREATE TABLE IF NOT EXISTS `exam_candidate_papers` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `candidate_id` INT NOT NULL,
    `exam_code` VARCHAR(50) NOT NULL,
    `generated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_candidate_paper_candidate` (`candidate_id`),
    UNIQUE KEY `uq_candidate_paper_code` (`exam_code`),
    CONSTRAINT `fk_candidate_paper_candidate` FOREIGN KEY (`candidate_id`) REFERENCES `exam_candidates` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `exam_paper_questions` (
    `id` INT NOT NULL AUTO_INCREMENT,
    `paper_id` INT NOT NULL,
    `question_id` INT NOT NULL,
    `order_index` INT NOT NULL,
    `options_json` TEXT DEFAULT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_paper_question_order` (`paper_id`, `order_index`),
    UNIQUE KEY `uq_paper_question` (`paper_id`, `question_id`),
    KEY `ix_exam_paper_questions_paper_id` (`paper_id`),
    CONSTRAINT `fk_paper_questions_paper` FOREIGN KEY (`paper_id`) REFERENCES `exam_candidate_papers` (`id`) ON DELETE CASCADE,
    CONSTRAINT `fk_paper_questions_question` FOREIGN KEY (`question_id`) REFERENCES `exam_questions` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
