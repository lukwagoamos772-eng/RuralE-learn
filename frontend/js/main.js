/** Application bootstrap for the authenticated shell (app.html) and the public catalogue. */
import { loadUser, ROLE_PREFIX } from './core/auth.js';
import { route, startRouter } from './core/router.js';
import { mountApp, mountPublic } from './components/shell.js';
import { registerServiceWorker } from './pwa/install.js';
import * as shared from './pages/shared.js';
import * as dash from './pages/dashboards.js';
import * as stu from './pages/student.js';
import * as tea from './pages/teacher.js';
import * as adm from './pages/admin.js';
import * as par from './pages/parent.js';
import * as cls from './pages/classroom.js';
import { reportsPage } from './pages/reports.js';
import { searchPage } from './pages/search.js';
import { publicCoursesPage } from './pages/public.js';
import { crudPage } from './components/crud.js';

const R = (role, pattern, fn) => route(`/${role}/${pattern}`, fn);
const common = (role) => {
  R(role, 'dashboard/', dash.dashboardPage); R(role, 'announcements/', shared.announcementsPage); R(role, 'messages/', shared.messagesPage);
  R(role, 'notifications/', shared.notificationsPage); R(role, 'settings/', shared.settingsPage);
};
['student', 'teacher', 'admin', 'parent'].forEach(common);
['student', 'teacher', 'admin', 'parent'].forEach((r) => R(r, 'search/', searchPage));
['student', 'teacher', 'parent'].forEach((r) => R(r, 'feedback/', shared.feedbackPage));
['student', 'teacher', 'admin'].forEach((r) => { R(r, 'library/', shared.libraryPage); R(r, 'forum/', shared.forumPage); });
['teacher', 'admin'].forEach((r) => { R(r, 'moderation/', shared.moderationPage); R(r, 'reports/', reportsPage); R(r, 'analytics/', dash.analyticsPage); R(r, 'courses/:id/builder/', tea.courseBuilderPage); R(r, 'assignments/', tea.assignmentsAdminPage); R(r, 'quizzes/', tea.quizzesAdminPage); });
['student', 'teacher'].forEach((r) => { R(r, 'classroom/', cls.classroomListPage); R(r, 'classroom/:id/', cls.classroomRoomPage); });
// student
R('student', 'courses/', stu.coursesPage); R('student', 'courses/:id/', stu.courseDetailPage); R('student', 'lessons/:id/', stu.lessonPage); R('student', 'assignments/', stu.assignmentsPage);
R('student', 'quizzes/', stu.quizzesPage); R('student', 'quizzes/:id/take/', stu.takeQuizPage); R('student', 'results/', stu.resultsPage); R('student', 'progress/', stu.progressPage);
R('student', 'attendance/', stu.attendancePage); R('student', 'timetable/', stu.timetablePage); R('student', 'achievements/', stu.achievementsPage); R('student', 'certificates/', stu.certificatesPage); R('student', 'study-companion/', stu.studyCompanionPage);
// teacher
R('teacher', 'courses/', () => tea.teacherCoursesPage(false)); R('teacher', 'students/', tea.teacherStudentsPage); R('teacher', 'question-bank/', tea.questionBankPage); R('teacher', 'attendance/', tea.attendancePageTeacher);
// admin
R('admin', 'courses/', () => tea.teacherCoursesPage(true)); R('admin', 'users/', () => adm.usersPage()); R('admin', 'students/', () => adm.usersPage('STUDENT')); R('admin', 'teachers/', () => adm.usersPage('TEACHER')); R('admin', 'parents/', () => adm.usersPage('PARENT')); R('admin', 'parent-links/', adm.parentLinksPage); R('admin', 'subjects/', adm.subjectsPage); R('admin', 'classes/', adm.classesPage);
R('admin', 'timetable/', adm.timetablePageAdmin); R('admin', 'assessments/', adm.assessmentsOverviewPage); R('admin', 'feedback/', adm.feedbackModerationPage); R('admin', 'audit-logs/', adm.auditLogsPage); R('admin', 'backups/', adm.backupsPage); R('admin', 'health/', adm.healthPage); R('admin', 'system-settings/', adm.systemSettingsPage);
// parent
R('parent', 'children/', par.childrenPage); R('parent', 'progress/', par.childProgressPage); R('parent', 'attendance/', par.childAttendancePage); R('parent', 'results/', par.childResultsPage);
// public
route('/courses/', publicCoursesPage);
void crudPage;

registerServiceWorker();
const user = await loadUser();
const first = location.pathname.split('/')[1];
const REDIRECT = { courses: 'courses', library: 'library', communication: 'forum', reports: 'reports' };
if (user) {
  const mine = ROLE_PREFIX[user.role];
  if (REDIRECT[first]) location.replace(`/${mine}/${REDIRECT[first]}/`);
  else if (first !== mine) location.replace(`/${mine}/dashboard/`);
  else { mountApp(user); startRouter(); }
} else if (first === 'courses') { mountPublic(null); startRouter(); }
else location.replace(`/login/?next=${encodeURIComponent(location.pathname)}`);
