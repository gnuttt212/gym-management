-- Gym Management Database Schema
CREATE DATABASE IF NOT EXISTS gym_management CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE gym_management;

CREATE TABLE email_logs (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	to_email VARCHAR(120) NOT NULL, 
	subject VARCHAR(255) NOT NULL, 
	body TEXT, 
	status ENUM('PENDING','SENT','FAILED') NOT NULL, 
	retry_count INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	updated_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE exercises (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE membership_plans (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	name VARCHAR(100) NOT NULL, 
	duration_months INTEGER NOT NULL, 
	price NUMERIC(12, 0) NOT NULL, 
	is_active BOOL NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE settings (
	`key` VARCHAR(50) NOT NULL, 
	value VARCHAR(255) NOT NULL, 
	PRIMARY KEY (`key`)
);

CREATE TABLE users (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	username VARCHAR(50) NOT NULL, 
	password_hash VARCHAR(256) NOT NULL, 
	`role` ENUM('ADMIN','RECEPTIONIST','TRAINER','CASHIER','MEMBER') NOT NULL, 
	is_active BOOL NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE trainers (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER NOT NULL, 
	full_name VARCHAR(100) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);

CREATE TABLE members (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	user_id INTEGER, 
	full_name VARCHAR(100) NOT NULL, 
	gender ENUM('MALE','FEMALE','OTHER') NOT NULL, 
	birth_year INTEGER NOT NULL, 
	phone VARCHAR(20) NOT NULL, 
	email VARCHAR(120), 
	trainer_id INTEGER, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id), 
	FOREIGN KEY(trainer_id) REFERENCES trainers (id)
);

CREATE TABLE subscriptions (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	member_id INTEGER NOT NULL, 
	plan_id INTEGER NOT NULL, 
	start_date DATE NOT NULL, 
	end_date DATE NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(member_id) REFERENCES members (id), 
	FOREIGN KEY(plan_id) REFERENCES membership_plans (id)
);

CREATE TABLE workout_plans (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	member_id INTEGER NOT NULL, 
	trainer_id INTEGER NOT NULL, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(member_id) REFERENCES members (id), 
	FOREIGN KEY(trainer_id) REFERENCES trainers (id)
);

CREATE TABLE invoices (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	subscription_id INTEGER NOT NULL, 
	price_snapshot NUMERIC(12, 0) NOT NULL, 
	status ENUM('UNPAID','PAID') NOT NULL, 
	payment_method ENUM('CASH','TRANSFER'), 
	paid_at DATETIME, 
	cashier_id INTEGER, 
	created_at DATETIME NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (subscription_id), 
	FOREIGN KEY(subscription_id) REFERENCES subscriptions (id), 
	FOREIGN KEY(cashier_id) REFERENCES users (id)
);

CREATE TABLE workout_plan_items (
	id INTEGER NOT NULL AUTO_INCREMENT, 
	plan_id INTEGER NOT NULL, 
	exercise_id INTEGER NOT NULL, 
	sets INTEGER NOT NULL, 
	reps_per_set INTEGER NOT NULL, 
	weekdays VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(plan_id) REFERENCES workout_plans (id) ON DELETE CASCADE, 
	FOREIGN KEY(exercise_id) REFERENCES exercises (id)
);
