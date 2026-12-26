-- ============================================================================
-- ThreatWise - Optional Starter Seed Data (MySQL)
-- Run AFTER schema.sql to load sample games, levels, questions, and options
-- for all 4 age groups so you can test the API immediately.
-- Safe to run once on a fresh database.
-- ============================================================================

USE threatwise_db;

-- Look up age group IDs
SET @ag_children = (SELECT id FROM age_groups WHERE code = 'children');
SET @ag_teens    = (SELECT id FROM age_groups WHERE code = 'teens');
SET @ag_adults   = (SELECT id FROM age_groups WHERE code = 'adults');
SET @ag_seniors  = (SELECT id FROM age_groups WHERE code = 'seniors');

-- ----------------------------------------------------------------------------
-- Sample Games (one per age group + an extra adults game)
-- ----------------------------------------------------------------------------
INSERT IGNORE INTO games (slug, title, description, game_type, age_group_id, difficulty, icon_name, display_order)
VALUES
    ('cyber-safety-adventure-kids', 'Cyber Safety Adventure',
     'Learn how to stay safe online while gaming, chatting, and sharing pictures.',
     'cyber_safety_adventure', @ag_children, 'easy', 'shield-kid', 1),

    ('password-fortress-teens', 'Password Fortress',
     'Build strong passwords and defeat hackers trying to break into your accounts.',
     'password_fortress', @ag_teens, 'easy', 'lock', 1),

    ('phishing-detective-adults', 'Phishing Detective',
     'Inspect realistic emails and messages to catch clever phishing traps before clicking.',
     'phishing_detective', @ag_adults, 'medium', 'search', 1),

    ('spot-the-fake-adults', 'Spot the Fake',
     'Identify deceptive websites, fake support alerts, and suspicious links.',
     'spot_the_fake', @ag_adults, 'medium', 'eye', 2),

    ('scam-shield-seniors', 'Cyber Safety Check',
     'Recognize bank impersonation, fake tech support calls, and gift-card scams.',
     'phishing_detective', @ag_seniors, 'easy', 'shield-check', 1);

-- ----------------------------------------------------------------------------
-- Levels for "Cyber Safety Adventure" (Children)
-- ----------------------------------------------------------------------------
SET @g_kids = (SELECT id FROM games WHERE slug = 'cyber-safety-adventure-kids');

INSERT IGNORE INTO levels (game_id, level_number, title, description, game_format, pass_score, max_points)
VALUES
    (@g_kids, 1, 'Safe Secrets', 'Decide what information is safe or unsafe to share online.', 'scenario', 50, 100),
    (@g_kids, 2, 'Friendly or Fishy?', 'Spot tricky messages from strangers in online games.', 'spot_the_fake', 50, 120);

SET @l_kids_1 = (SELECT id FROM levels WHERE game_id = @g_kids AND level_number = 1);
SET @l_kids_2 = (SELECT id FROM levels WHERE game_id = @g_kids AND level_number = 2);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_kids_1, 1, 'single_choice',
     'Someone you just met in a game asks for your home address to send you free coins. What should you do?',
     'Never share your home address or personal details with strangers online. Tell a trusted adult.', 50),
    (@l_kids_1, 2, 'true_false',
     'True or False: It is safe to share your favorite color as a game nickname.',
     'A favorite color does not reveal your real identity, so it is much safer than using your full name.', 50);

SET @q_k1_1 = (SELECT id FROM questions WHERE level_id = @l_kids_1 AND question_order = 1);
SET @q_k1_2 = (SELECT id FROM questions WHERE level_id = @l_kids_1 AND question_order = 2);

INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_k1_1, 1, 'Send your address quickly to get the coins', FALSE),
    (@q_k1_1, 2, 'Say no, do not share personal info, and tell a parent or teacher', TRUE),
    (@q_k1_1, 3, 'Send only your school name instead', FALSE),
    (@q_k1_2, 1, 'True', TRUE),
    (@q_k1_2, 2, 'False', FALSE);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_kids_2, 1, 'single_choice',
     'You see a pop-up saying "YOU WON A FREE TABLET! Click here now!" What is the safest action?',
     'Prize pop-ups are often tricks to install bad software or steal info. Close the pop-up or ask an adult.', 60),
    (@l_kids_2, 2, 'single_choice',
     'A player asks for your account password to help you level up. What should you do?',
     'Never share your password with anyone except a parent or guardian.', 60);

SET @q_k2_1 = (SELECT id FROM questions WHERE level_id = @l_kids_2 AND question_order = 1);
SET @q_k2_2 = (SELECT id FROM questions WHERE level_id = @l_kids_2 AND question_order = 2);

INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_k2_1, 1, 'Click it before the timer runs out', FALSE),
    (@q_k2_1, 2, 'Do not click it and tell a trusted adult', TRUE),
    (@q_k2_2, 1, 'Share it because they promised to give it back', FALSE),
    (@q_k2_2, 2, 'Keep your password secret and refuse', TRUE);

-- ----------------------------------------------------------------------------
-- Levels for "Password Fortress" (Teens)
-- ----------------------------------------------------------------------------
SET @g_teens = (SELECT id FROM games WHERE slug = 'password-fortress-teens');

INSERT IGNORE INTO levels (game_id, level_number, title, description, game_format, pass_score, max_points)
VALUES
    (@g_teens, 1, 'Build the Gate', 'Pick stronger passwords and spot weak habits.', 'password_check', 50, 100),
    (@g_teens, 2, 'Double Lock Defense', 'Use MFA and unique passwords to protect your accounts.', 'quiz', 50, 150);

SET @l_teens_1 = (SELECT id FROM levels WHERE game_id = @g_teens AND level_number = 1);
SET @l_teens_2 = (SELECT id FROM levels WHERE game_id = @g_teens AND level_number = 2);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_teens_1, 1, 'single_choice',
     'Which password is the strongest?',
     'Long passphrases mixing unrelated words, numbers, and symbols are far harder to crack.', 50),
    (@l_teens_1, 2, 'single_choice',
     'Why is reusing one password on every app risky?',
     'If one site suffers a data breach, attackers can try that same password on all your other accounts.', 50);

SET @q_t1_1 = (SELECT id FROM questions WHERE level_id = @l_teens_1 AND question_order = 1);
SET @q_t1_2 = (SELECT id FROM questions WHERE level_id = @l_teens_1 AND question_order = 2);

INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_t1_1, 1, 'password123', FALSE),
    (@q_t1_1, 2, 'alex2010', FALSE),
    (@q_t1_1, 3, 'Green!Tiger#Runs42Lakes', TRUE),
    (@q_t1_2, 1, 'It makes your phone slower', FALSE),
    (@q_t1_2, 2, 'One leaked password can expose all your other accounts', TRUE);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_teens_2, 1, 'single_choice',
     'What does Two-Factor Authentication (2FA) add to your login?',
     '2FA adds a second verification step (like an authenticator code), blocking logins even if someone knows your password.', 75),
    (@l_teens_2, 2, 'short_answer',
     'What 3-letter abbreviation stands for Multi-Factor Authentication?',
     'MFA stands for Multi-Factor Authentication.', 75);

UPDATE questions SET correct_text = 'MFA' WHERE level_id = @l_teens_2 AND question_order = 2;

SET @q_t2_1 = (SELECT id FROM questions WHERE level_id = @l_teens_2 AND question_order = 1);
INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_t2_1, 1, 'A second proof of identity after your password', TRUE),
    (@q_t2_1, 2, 'A brighter screen theme', FALSE),
    (@q_t2_1, 3, 'Automatic file deletion', FALSE);

-- ----------------------------------------------------------------------------
-- Levels for "Phishing Detective" (Adults)
-- ----------------------------------------------------------------------------
SET @g_adults = (SELECT id FROM games WHERE slug = 'phishing-detective-adults');

INSERT IGNORE INTO levels (game_id, level_number, title, description, game_format, pass_score, max_points)
VALUES
    (@g_adults, 1, 'Inbox Red Flags', 'Inspect sender addresses and urgency cues in emails.', 'phishing_inspect', 50, 100),
    (@g_adults, 2, 'Invoice Trap', 'Spot spoofed business invoices and credential harvesters.', 'phishing_inspect', 50, 150);

SET @l_ad_1 = (SELECT id FROM levels WHERE game_id = @g_adults AND level_number = 1);
SET @l_ad_2 = (SELECT id FROM levels WHERE game_id = @g_adults AND level_number = 2);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, metadata_json, explanation, points)
VALUES
    (@l_ad_1, 1, 'single_choice',
     'Inspect the email shown below. Is it legitimate or phishing?',
     JSON_OBJECT(
         'sender_name', 'Payroll Support',
         'sender_email', 'support@payr0ll-secure-check.xyz',
         'subject', 'URGENT: Account suspended in 2 hours!',
         'body', 'Click http://payr0ll-secure-check.xyz/verify to confirm your bank login immediately.'
     ),
     'The look-alike domain (payr0ll with a zero), urgent threat, and suspicious login link are classic phishing signs.', 50),
    (@l_ad_1, 2, 'multiple_choice',
     'Which of the following are common phishing red flags? (Select all that apply)',
     NULL,
     'Urgency, mismatched sender domains, and requests for OTPs or passwords are strong warning signs.', 50);

SET @q_a1_1 = (SELECT id FROM questions WHERE level_id = @l_ad_1 AND question_order = 1);
SET @q_a1_2 = (SELECT id FROM questions WHERE level_id = @l_ad_1 AND question_order = 2);

INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_a1_1, 1, 'Legitimate payroll email', FALSE),
    (@q_a1_1, 2, 'Phishing email — do not click or enter credentials', TRUE),
    (@q_a1_2, 1, 'Urgent threat to close your account immediately', TRUE),
    (@q_a1_2, 2, 'Misspelled or look-alike sender domain', TRUE),
    (@q_a1_2, 3, 'Requesting your one-time password (OTP)', TRUE),
    (@q_a1_2, 4, 'Advising you to open the official app yourself', FALSE);

INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, metadata_json, explanation, points)
VALUES
    (@l_ad_2, 1, 'single_choice',
     'An unexpected PDF invoice arrives asking you to enable macros to view the amount due. What should you do?',
     JSON_OBJECT(
         'sender_name', 'Billing Dept',
         'sender_email', 'billing@unknown-vendor-mail.top',
         'subject', 'Overdue Invoice #88412'
     ),
     'Never enable macros or open unexpected attachments from unknown senders. Verify directly with the real vendor using trusted contact info.', 150);

SET @q_a2_1 = (SELECT id FROM questions WHERE level_id = @l_ad_2 AND question_order = 1);
INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_a2_1, 1, 'Enable macros to check the invoice amount', FALSE),
    (@q_a2_1, 2, 'Do not enable macros; verify independently through known official channels', TRUE);

-- ----------------------------------------------------------------------------
-- Level for "Spot the Fake" (Adults)
-- ----------------------------------------------------------------------------
SET @g_fake = (SELECT id FROM games WHERE slug = 'spot-the-fake-adults');

INSERT IGNORE INTO levels (game_id, level_number, title, description, game_format, pass_score, max_points)
VALUES
    (@g_fake, 1, 'Look-alike URLs', 'Spot deceptive domains pretending to be real brands.', 'spot_the_fake', 100, 100);

SET @l_fk_1 = (SELECT id FROM levels WHERE game_id = @g_fake AND level_number = 1);
INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_fk_1, 1, 'single_choice',
     'Which URL looks most suspicious when pretending to be your bank "SafeBank"?',
     'Attackers put trusted brand names as subdomains before an unrelated domain like "login-check.xyz".', 100);

SET @q_f1_1 = (SELECT id FROM questions WHERE level_id = @l_fk_1 AND question_order = 1);
INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_f1_1, 1, 'https://www.safebank.com/login', FALSE),
    (@q_f1_1, 2, 'http://safebank.com.login-check.xyz/verify', TRUE);

-- ----------------------------------------------------------------------------
-- Level for "Cyber Safety Check" (Seniors)
-- ----------------------------------------------------------------------------
SET @g_seniors = (SELECT id FROM games WHERE slug = 'scam-shield-seniors');

INSERT IGNORE INTO levels (game_id, level_number, title, description, game_format, pass_score, max_points)
VALUES
    (@g_seniors, 1, 'Phone & SMS Scams', 'Stay calm and spot urgent impersonation scams.', 'scenario', 100, 100);

SET @l_sn_1 = (SELECT id FROM levels WHERE game_id = @g_seniors AND level_number = 1);
INSERT IGNORE INTO questions (level_id, question_order, question_type, prompt, explanation, points)
VALUES
    (@l_sn_1, 1, 'single_choice',
     'A caller claiming to be from your bank asks for the 6-digit code just texted to your phone. What should you do?',
     'Real banks never ask for one-time SMS codes over the phone. Hang up and call the number printed on your card.', 100);

SET @q_s1_1 = (SELECT id FROM questions WHERE level_id = @l_sn_1 AND question_order = 1);
INSERT IGNORE INTO question_options (question_id, option_order, option_text, is_correct) VALUES
    (@q_s1_1, 1, 'Read the code to stop the supposed fraud', FALSE),
    (@q_s1_1, 2, 'Hang up and call the official bank number on your card', TRUE);
