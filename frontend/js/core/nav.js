const N = (label, path, icon) => ({ label, path, icon });
export const NAV = {
  student: [N('Dashboard', 'dashboard', 'grid'), N('My Courses', 'courses', 'book'), N('Assignments', 'assignments', 'clipboard'), N('Quizzes', 'quizzes', 'file'),
    N('Progress', 'progress', 'chart'), N('Library', 'library', 'folder'), N('Messages', 'messages', 'mail'), N('Announcements', 'announcements', 'megaphone'),
    N('Study Companion', 'study-companion', 'bot'), N('Achievements', 'achievements', 'award'), N('Certificates', 'certificates', 'award'), N('Attendance', 'attendance', 'check'),
    N('Timetable', 'timetable', 'calendar'), N('Discussions', 'forum', 'chat'), N('Classroom', 'classroom', 'video'), N('Feedback', 'feedback', 'star'), N('Settings', 'settings', 'settings')],
  teacher: [N('Dashboard', 'dashboard', 'grid'), N('Courses', 'courses', 'book'), N('Students', 'students', 'users'), N('Assignments', 'assignments', 'clipboard'), N('Quizzes', 'quizzes', 'file'),
    N('Question Bank', 'question-bank', 'list'), N('Attendance', 'attendance', 'check'), N('Announcements', 'announcements', 'megaphone'), N('Messages', 'messages', 'mail'),
    N('Library', 'library', 'folder'), N('Discussions', 'forum', 'chat'), N('Classroom', 'classroom', 'video'), N('Analytics', 'analytics', 'chart'), N('Reports', 'reports', 'file'), N('Feedback', 'feedback', 'star'), N('Settings', 'settings', 'settings')],
  admin: [N('Dashboard', 'dashboard', 'grid'), N('Users', 'users', 'users'), N('Students', 'students', 'users'), N('Teachers', 'teachers', 'school'), N('Parents', 'parents', 'user'), N('Parent Links', 'parent-links', 'link'), N('Subjects', 'subjects', 'book'), N('Classes', 'classes', 'school'),
    N('Courses', 'courses', 'book'), N('Timetable', 'timetable', 'calendar'), N('Assessments', 'assessments', 'clipboard'), N('Library', 'library', 'folder'), N('Announcements', 'announcements', 'megaphone'),
    N('Discussions', 'forum', 'chat'), N('User Feedback', 'feedback', 'star'), N('Reports', 'reports', 'file'), N('Analytics', 'analytics', 'chart'), N('Audit Logs', 'audit-logs', 'shield'), N('Backups', 'backups', 'db'),
    N('System Health', 'health', 'wifi'), N('System Settings', 'system-settings', 'settings'), N('My Settings', 'settings', 'user')],
  parent: [N('Dashboard', 'dashboard', 'grid'), N('Children', 'children', 'users'), N('Progress', 'progress', 'chart'), N('Attendance', 'attendance', 'check'), N('Results', 'results', 'file'),
    N('Announcements', 'announcements', 'megaphone'), N('Messages', 'messages', 'mail'), N('Feedback', 'feedback', 'star'), N('Settings', 'settings', 'settings')],
};
export const BOTTOM = { student: ['dashboard', 'courses', 'assignments', 'quizzes', 'messages'], teacher: ['dashboard', 'courses', 'assignments', 'messages', 'reports'], admin: ['dashboard', 'users', 'courses', 'reports', 'health'], parent: ['dashboard', 'children', 'progress', 'messages', 'settings'] };
