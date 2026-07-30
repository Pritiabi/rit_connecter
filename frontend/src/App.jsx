import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route } from 'react-router-dom'

import { AuthProvider } from './context/AuthContext'
import ProtectedRoute from './components/auth/ProtectedRoute'
import RedirectIfAuthenticated from './components/auth/RedirectIfAuthenticated'

import AdminLayout from './components/layout/AdminLayout'
import StudentLayout from './components/layout/StudentLayout'
import FullPageLoader from './components/ui/FullPageLoader'

import Landing from './pages/Landing'
import NotFound from './pages/NotFound'

// Every page below is route-split via React.lazy — each is its own chunk,
// fetched only when its route is actually visited, so e.g. a student
// scanning a QR code never downloads the admin analytics/export bundle
// (PDF generation, chart components, etc.) and vice versa.
const AdminLogin = lazy(() => import('./pages/admin/AdminLogin'))
const AdminRegister = lazy(() => import('./pages/admin/AdminRegister'))
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'))
const CreateEvent = lazy(() => import('./pages/admin/CreateEvent'))
const EventDetails = lazy(() => import('./pages/admin/EventDetails'))
const QRCodePage = lazy(() => import('./pages/admin/QRCodePage'))
const CreateQuiz = lazy(() => import('./pages/admin/CreateQuiz'))
const EditQuiz = lazy(() => import('./pages/admin/EditQuiz'))
const AIQuizPage = lazy(() => import('./pages/admin/AIQuizPage'))
const AIReviewPage = lazy(() => import('./pages/admin/AIReviewPage'))
const QuizSessionSetup = lazy(() => import('./pages/admin/QuizSessionSetup'))
const LiveQuizControl = lazy(() => import('./pages/admin/LiveQuizControl'))
const LiveLeaderboard = lazy(() => import('./pages/admin/LiveLeaderboard'))
const FullscreenLeaderboard = lazy(() => import('./pages/admin/FullscreenLeaderboard'))
const WinnerScreen = lazy(() => import('./pages/admin/WinnerScreen'))
const EventHistory = lazy(() => import('./pages/admin/EventHistory'))
const AnalyticsDashboard = lazy(() => import('./pages/admin/AnalyticsDashboard'))
const TeamReport = lazy(() => import('./pages/admin/TeamReport'))
const QuestionAnalytics = lazy(() => import('./pages/admin/QuestionAnalytics'))
const ExportPage = lazy(() => import('./pages/admin/ExportPage'))
const PDFPreview = lazy(() => import('./pages/admin/PDFPreview'))

const StudentJoin = lazy(() => import('./pages/student/StudentJoin'))
const TeamRegistration = lazy(() => import('./pages/student/TeamRegistration'))
const WaitingLobby = lazy(() => import('./pages/student/WaitingLobby'))
const StudentQuiz = lazy(() => import('./pages/student/StudentQuiz'))
const StudentLeaderboard = lazy(() => import('./pages/student/StudentLeaderboard'))

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Suspense fallback={<FullPageLoader />}>
          <Routes>
            <Route path="/" element={<Landing />} />

            {/* Admin — auth (bounces back to the dashboard if already logged in) */}
            <Route element={<RedirectIfAuthenticated />}>
              <Route path="/admin/login" element={<AdminLogin />} />
              <Route path="/admin/register" element={<AdminRegister />} />
            </Route>

            {/* Admin — dashboard shell, requires a valid session */}
            <Route element={<ProtectedRoute />}>
              <Route path="/admin" element={<AdminLayout />}>
                <Route path="dashboard" element={<AdminDashboard />} />
                <Route path="history" element={<EventHistory />} />
                <Route path="events/new" element={<CreateEvent />} />
                <Route path="events/:eventId" element={<EventDetails />} />
                <Route path="events/:eventId/quizzes/new" element={<CreateQuiz />} />
                <Route path="events/:eventId/quizzes/:quizId/edit" element={<EditQuiz />} />
                <Route path="events/:eventId/quizzes/:quizId/generate" element={<AIQuizPage />} />
                <Route path="events/:eventId/quizzes/:quizId/generate/review" element={<AIReviewPage />} />
                <Route path="events/:eventId/live" element={<QuizSessionSetup />} />
                <Route path="events/:eventId/live/:sessionId" element={<LiveQuizControl />} />
                <Route path="events/:eventId/sessions/:sessionId/leaderboard" element={<LiveLeaderboard />} />
                <Route path="events/:eventId/analytics" element={<AnalyticsDashboard />} />
                <Route path="events/:eventId/teams/:teamId" element={<TeamReport />} />
                <Route path="events/:eventId/questions/:questionId" element={<QuestionAnalytics />} />
                <Route path="events/:eventId/export" element={<ExportPage />} />
                <Route path="events/:eventId/export/preview/:report" element={<PDFPreview />} />
              </Route>

              {/* Admin — full-screen projector views, deliberately outside AdminLayout */}
              <Route path="/admin/events/:eventId/qr" element={<QRCodePage />} />
              <Route
                path="/admin/events/:eventId/sessions/:sessionId/leaderboard/fullscreen"
                element={<FullscreenLeaderboard />}
              />
              <Route path="/admin/events/:eventId/sessions/:sessionId/winners" element={<WinnerScreen />} />
            </Route>

            {/* Student — join + registration */}
            <Route path="/join" element={<StudentLayout />}>
              <Route index element={<StudentJoin />} />
            </Route>
            <Route path="/join/:joinCode" element={<StudentLayout />}>
              <Route index element={<StudentJoin />} />
              <Route path="register" element={<TeamRegistration />} />
            </Route>

            {/* Student — live gameplay */}
            <Route path="/play/:joinCode" element={<StudentLayout />}>
              <Route path="lobby" element={<WaitingLobby />} />
              <Route path="quiz" element={<StudentQuiz />} />
            </Route>

            {/* Student — leaderboard, keyed by session rather than join code */}
            <Route path="/student/session/:sessionId" element={<StudentLayout />}>
              <Route path="leaderboard" element={<StudentLeaderboard />} />
            </Route>

            <Route path="*" element={<NotFound />} />
          </Routes>
        </Suspense>
      </AuthProvider>
    </BrowserRouter>
  )
}
