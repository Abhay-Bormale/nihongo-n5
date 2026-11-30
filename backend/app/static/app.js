// State
let state = {
  activeTab: 'dashboard',
  lessons: [],
  selectedLessonId: null,
  practiceSession: {
    items: [],
    currentIndex: 0,
    score: 0,
    answers: [],
  },
};

// DOM Elements
const navTabs = document.querySelectorAll('.nav-tab');
const tabPanes = document.querySelectorAll('.tab-pane');
const authView = document.getElementById('auth-view');
const learnerApp = document.getElementById('learner-app');
const authForm = document.getElementById('auth-form');
const authMessage = document.getElementById('auth-message');
const authSubmit = document.getElementById('auth-submit');
const authToggle = document.getElementById('auth-toggle');
const signOut = document.getElementById('sign-out');
const dashboardNext = document.getElementById('dashboard-next');
const dashboardFocus = document.getElementById('dashboard-focus');
const dashboardMessage = document.getElementById('dashboard-message');
let registering = false;
let accountRequests = new AbortController();

// Learn elements
const lessonListEl = document.getElementById('lesson-list');
const lessonEmptyState = document.getElementById('lesson-empty-state');
const lessonCard = document.getElementById('lesson-card');
const lessonOrderTag = document.getElementById('lesson-order-tag');
const lessonTitle = document.getElementById('lesson-title');
const lessonStatusBadge = document.getElementById('lesson-status-badge');
const lessonContent = document.getElementById('lesson-content');
const lessonExamples = document.getElementById('lesson-examples');
const btnCompleteLesson = document.getElementById('btn-complete-lesson');
const lessonMsg = document.getElementById('lesson-msg');

// Practice elements
const practiceMinutesInput = document.getElementById('practice-minutes');
const minutesDisplay = document.getElementById('minutes-display');
const btnStartChapter = document.getElementById('btn-start-chapter');
const practiceSetupCard = document.getElementById('practice-setup-card');
const practiceSessionCard = document.getElementById('practice-session-card');
const practiceSummaryCard = document.getElementById('practice-summary-card');
const practiceError = document.getElementById('practice-error');

const questionIndexBadge = document.getElementById('question-index-badge');
const categoryBadge = document.getElementById('category-badge');
const sessionProgressBar = document.getElementById('session-progress-bar');
const questionPrompt = document.getElementById('question-prompt');
const optionsContainer = document.getElementById('options-container');
const feedbackPanel = document.getElementById('feedback-panel');
const feedbackHeader = document.getElementById('feedback-header');
const feedbackIcon = document.getElementById('feedback-icon');
const feedbackTitle = document.getElementById('feedback-title');
const whyWrongRow = document.getElementById('why-wrong-row');
const whyWrongText = document.getElementById('why-wrong-text');
const explanationText = document.getElementById('explanation-text');
const btnNextQuestion = document.getElementById('btn-next-question');

const summaryScore = document.getElementById('summary-score');
const summaryAccuracy = document.getElementById('summary-accuracy');
const summaryCount = document.getElementById('summary-count');
const btnPracticeAgain = document.getElementById('btn-practice-again');
const btnViewProfileFromSummary = document.getElementById('btn-view-profile-from-summary');

// Profile elements
const profileCompletedLessons = document.getElementById('profile-completed-lessons');
const profileTotalAttempts = document.getElementById('profile-total-attempts');
const profileAccuracy = document.getElementById('profile-accuracy');
const categoryBarsContainer = document.getElementById('category-bars-container');

// Init
document.addEventListener('DOMContentLoaded', async () => {
  initEventListeners();
  try {
    const res = await fetch('/auth/me', { cache: 'no-store' });
    if (res.ok) showDashboard(await res.json());
    else if (res.status !== 401) throw new Error();
  } catch {
    authMessage.textContent = 'Could not connect. Try signing in again.';
  } finally {
    authSubmit.disabled = false;
    authToggle.disabled = false;
  }
});

function initEventListeners() {
  authForm.addEventListener('submit', handleAuth);
  authToggle.addEventListener('click', () => setAuthMode(!registering));
  signOut.addEventListener('click', handleSignOut);
  document.getElementById('dashboard-learn').addEventListener('click', () => {
    state.selectedLessonId = (state.lessons.find((lesson) => !lesson.completed && !lesson.locked) || {}).id;
    switchTab('learn');
  });
  document.getElementById('dashboard-practice').addEventListener('click', () => switchTab('practice'));
  document.getElementById('dashboard-profile').addEventListener('click', () => switchTab('profile'));

  navTabs.forEach((tab) => {
    tab.addEventListener('click', () => {
      const targetTab = tab.getAttribute('data-tab');
      switchTab(targetTab);
    });
  });

  practiceMinutesInput.addEventListener('input', (e) => {
    const val = e.target.value;
    minutesDisplay.textContent = `${val} min (${val * 60}s)`;
  });

  btnCompleteLesson.addEventListener('click', handleCompleteLesson);
  btnStartChapter.addEventListener('click', handleStartChapter);
  btnNextQuestion.addEventListener('click', handleNextQuestion);
  btnPracticeAgain.addEventListener('click', resetPractice);
  btnViewProfileFromSummary.addEventListener('click', () => switchTab('profile'));
}

function setAuthMode(createAccount) {
  registering = createAccount;
  const displayName = document.getElementById('display-name');
  document.getElementById('display-name-field').classList.toggle('hidden', !registering);
  displayName.disabled = !registering;
  displayName.required = registering;
  document.getElementById('password').autocomplete = registering ? 'new-password' : 'current-password';
  document.getElementById('auth-title').textContent = registering ? 'Create an account' : 'Sign in';
  authSubmit.textContent = registering ? 'Create account' : 'Sign in';
  authToggle.textContent = registering ? 'Back to sign in' : 'Create an account';
  authMessage.textContent = '';
}

async function handleAuth(event) {
  event.preventDefault();
  authMessage.textContent = '';
  authSubmit.disabled = true;
  authToggle.disabled = true;
  try {
    const form = Object.fromEntries(new FormData(authForm));
    const res = await fetch(registering ? '/auth/register' : '/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    });
    const data = await res.json();
    if (!res.ok) {
      authMessage.textContent = typeof data.detail === 'string' ? data.detail : 'Check the form and try again.';
      return;
    }
    authForm.reset();
    showDashboard(data);
  } catch {
    authMessage.textContent = 'Could not connect. Try again.';
  } finally {
    authSubmit.disabled = false;
    authToggle.disabled = false;
  }
}

function showDashboard(account) {
  document.getElementById('account-name').textContent = account.display_name;
  document.getElementById('dashboard-greeting').textContent = `Welcome, ${account.display_name}`;
  authView.classList.add('hidden');
  learnerApp.classList.remove('hidden');
  switchTab('dashboard');
}

function showSignIn(message = '') {
  accountRequests.abort();
  accountRequests = new AbortController();
  state.lessons = [];
  state.selectedLessonId = null;
  state.practiceSession = { items: [], currentIndex: 0, score: 0, answers: [] };
  lessonListEl.replaceChildren();
  lessonCard.classList.add('hidden');
  lessonEmptyState.classList.remove('hidden');
  categoryBarsContainer.replaceChildren();
  optionsContainer.replaceChildren();
  [profileCompletedLessons, profileTotalAttempts, profileAccuracy].forEach((stat) => {
    stat.textContent = '—';
  });
  practiceError.classList.add('hidden');
  resetPractice();
  learnerApp.classList.add('hidden');
  authView.classList.remove('hidden');
  setAuthMode(false);
  authMessage.textContent = message;
  document.getElementById('username').focus();
}

async function handleSignOut() {
  signOut.disabled = true;
  try {
    const res = await fetch('/auth/logout', { method: 'POST' });
    if (!res.ok) throw new Error();
    showSignIn();
  } catch {
    window.alert('Could not sign out. Try again.');
  } finally {
    signOut.disabled = false;
  }
}

async function accountFetch(url, options) {
  const signal = accountRequests.signal;
  const res = await fetch(url, { ...options, signal, cache: 'no-store' });
  if (res.status === 401 && !signal.aborted) showSignIn('Your session expired. Please sign in again.');
  return res;
}

async function loadDashboard() {
  const signal = accountRequests.signal;
  dashboardMessage.textContent = '';
  dashboardNext.textContent = 'Loading your syllabus…';
  dashboardFocus.textContent = 'Loading your practice history…';
  const stats = ['lessons', 'attempts', 'accuracy'].map((key) => document.getElementById(`dashboard-${key}`));
  stats.forEach((stat) => { stat.textContent = '—'; });
  try {
    const lessons = await accountFetch('/lessons');
    if (!lessons.ok) throw new Error();
    const syllabus = await lessons.json();
    if (signal.aborted) return;
    state.lessons = syllabus;
    const next = syllabus.find((lesson) => !lesson.completed && !lesson.locked);
    dashboardNext.textContent = next ? next.title : 'You have completed the syllabus. Review any lesson.';
    const completed = syllabus.filter((lesson) => lesson.completed).length;
    stats[0].textContent = `${completed} / ${syllabus.length}`;
    const profile = await accountFetch('/profile');
    if (!profile.ok) throw new Error();
    const data = await profile.json();
    if (signal.aborted) return;
    stats[1].textContent = data.total_attempts;
    stats[2].textContent = data.total_attempts ? `${data.global_accuracy}%` : '—';
    const review = Object.values(data.categories)
      .filter((category) => category.total_attempts > category.correct_attempts)
      .sort((a, b) => b.weakness - a.weakness)[0];
    if (review) {
      dashboardFocus.textContent = `Suggested review: ${review.category.replaceAll('_', ' ')}. Your next chapter adapts to your answers.`;
    } else {
      dashboardFocus.textContent = completed
        ? 'Start a chapter based on the lessons you’ve completed.'
        : 'Complete your first lesson to unlock practice questions.';
    }
  } catch {
    if (signal.aborted) return;
    if (dashboardNext.textContent.startsWith('Loading')) dashboardNext.textContent = 'Open lessons to view the syllabus.';
    dashboardFocus.textContent = 'Open practice to start a chapter.';
    dashboardMessage.textContent = 'Could not load your progress. Try opening Dashboard again.';
  }
}

function switchTab(tabName) {
  state.activeTab = tabName;
  navTabs.forEach((t) => {
    t.classList.toggle('active', t.getAttribute('data-tab') === tabName);
  });
  tabPanes.forEach((p) => {
    p.classList.toggle('active', p.id === `tab-${tabName}`);
  });
  refreshActiveTab();
}

function refreshActiveTab() {
  if (state.activeTab === 'dashboard') {
    loadDashboard();
  } else if (state.activeTab === 'learn') {
    loadLessons();
  } else if (state.activeTab === 'profile') {
    loadProfile();
  }
}

// ----------------- LEARN TAB -----------------
async function loadLessons() {
  const signal = accountRequests.signal;
  try {
    const res = await accountFetch('/lessons');
    if (!res.ok) throw new Error('Could not load lessons');
    const lessons = await res.json();
    if (signal.aborted) return;
    state.lessons = lessons;
    renderLessonList();
    if (state.selectedLessonId) {
      await loadLessonDetail(state.selectedLessonId);
    }
  } catch (err) {
    console.error('Failed to load lessons', err);
  }
}

function renderLessonList() {
  lessonListEl.innerHTML = '';
  state.lessons.forEach((l) => {
    const li = document.createElement('li');
    li.className = `lesson-item ${l.completed ? 'completed' : ''} ${l.locked ? 'locked' : ''} ${
      l.id === state.selectedLessonId ? 'active' : ''
    }`;

    const titleSpan = document.createElement('span');
    titleSpan.className = 'lesson-item-title';
    titleSpan.textContent = l.title;

    const badge = document.createElement('span');
    badge.className = `status-badge ${l.completed ? 'completed' : l.locked ? 'locked' : 'available'}`;
    badge.textContent = l.completed ? '✓ Done' : l.locked ? '🔒 Locked' : 'Start';

    li.appendChild(titleSpan);
    li.appendChild(badge);

    li.addEventListener('click', () => {
      loadLessonDetail(l.id);
    });

    lessonListEl.appendChild(li);
  });
}

async function loadLessonDetail(lessonId) {
  const signal = accountRequests.signal;
  state.selectedLessonId = lessonId;
  renderLessonList();
  try {
    const res = await accountFetch(`/lessons/${lessonId}`);
    if (!res.ok) throw new Error('Lesson not found');
    const lesson = await res.json();
    if (signal.aborted || state.selectedLessonId !== lessonId) return;

    lessonEmptyState.classList.add('hidden');
    lessonCard.classList.remove('hidden');

    lessonOrderTag.textContent = `Lesson ${lesson.order}`;
    lessonTitle.textContent = lesson.title;
    lessonContent.textContent = lesson.content;

    lessonStatusBadge.className = `status-badge ${
      lesson.completed ? 'completed' : lesson.locked ? 'locked' : 'available'
    }`;
    lessonStatusBadge.textContent = lesson.completed ? 'Completed' : lesson.locked ? 'Prerequisites Locked' : 'Available';

    lessonExamples.innerHTML = '';
    lesson.examples.forEach((ex) => {
      const card = document.createElement('div');
      card.className = 'example-card';
      card.innerHTML = `
        <div class="example-jp">${ex.japanese}</div>
        <div class="example-romaji">${ex.romaji}</div>
        <div class="example-en">${ex.english}</div>
      `;
      lessonExamples.appendChild(card);
    });

    lessonMsg.classList.add('hidden');
    if (lesson.completed) {
      btnCompleteLesson.textContent = 'Completed ✓';
      btnCompleteLesson.disabled = true;
      btnCompleteLesson.className = 'btn btn-secondary';
    } else if (lesson.locked) {
      btnCompleteLesson.textContent = 'Locked (Incomplete Prerequisites)';
      btnCompleteLesson.disabled = true;
      btnCompleteLesson.className = 'btn btn-secondary';
    } else {
      btnCompleteLesson.textContent = 'Mark as Completed';
      btnCompleteLesson.disabled = false;
      btnCompleteLesson.className = 'btn btn-primary';
    }
  } catch (err) {
    console.error(err);
  }
}

async function handleCompleteLesson() {
  const lessonId = state.selectedLessonId;
  if (!lessonId) return;
  const signal = accountRequests.signal;
  btnCompleteLesson.disabled = true;
  try {
    const res = await accountFetch(`/lessons/${lessonId}/complete`, {
      method: 'POST',
    });
    if (res.status === 409) {
      const data = await res.json();
      if (signal.aborted || state.selectedLessonId !== lessonId) return;
      lessonMsg.className = 'msg-alert msg-error';
      lessonMsg.textContent = data.detail || 'Cannot complete: prerequisites not met.';
      lessonMsg.classList.remove('hidden');
      btnCompleteLesson.disabled = false;
      return;
    }
    if (!res.ok) throw new Error('Failed to complete');
    if (signal.aborted) return;
    await loadLessons();
    if (signal.aborted || state.selectedLessonId !== lessonId) return;

    lessonMsg.className = 'msg-alert msg-success';
    lessonMsg.textContent = 'Lesson marked as completed! Unlocked items added to adaptive pool.';
    lessonMsg.classList.remove('hidden');

  } catch (err) {
    if (signal.aborted || state.selectedLessonId !== lessonId) return;
    btnCompleteLesson.disabled = false;
    lessonMsg.className = 'msg-alert msg-error';
    lessonMsg.textContent = 'Could not save your progress. Try again.';
  }
}

// ----------------- PRACTICE TAB -----------------
async function handleStartChapter() {
  const signal = accountRequests.signal;
  practiceError.classList.add('hidden');
  btnStartChapter.disabled = true;
  const minutes = parseInt(practiceMinutesInput.value, 10) || 10;
  try {
    const res = await accountFetch(`/chapter?minutes=${minutes}`);
    if (!res.ok) throw new Error('Could not start chapter');
    const data = await res.json();
    if (signal.aborted) return;
    if (!data.items || data.items.length === 0) {
      practiceError.textContent = 'No new questions are available. Complete another lesson or return after the 24-hour review interval.';
      practiceError.classList.remove('hidden');
      return;
    }

    state.practiceSession = {
      items: data.items,
      currentIndex: 0,
      score: 0,
      answers: [],
    };

    practiceSetupCard.classList.add('hidden');
    practiceSummaryCard.classList.add('hidden');
    practiceSessionCard.classList.remove('hidden');

    renderCurrentQuestion();
  } catch (err) {
    if (signal.aborted) return;
    practiceError.textContent = 'Error starting practice session.';
    practiceError.classList.remove('hidden');
  } finally {
    btnStartChapter.disabled = false;
  }
}

function renderCurrentQuestion() {
  const session = state.practiceSession;
  const current = session.items[session.currentIndex];
  const total = session.items.length;

  questionIndexBadge.textContent = `Question ${session.currentIndex + 1} of ${total}`;
  categoryBadge.textContent = current.primary_error_category.replace('_', ' ');

  const progressPct = ((session.currentIndex) / total) * 100;
  sessionProgressBar.style.width = `${progressPct}%`;

  questionPrompt.textContent = current.prompt;
  optionsContainer.innerHTML = '';
  feedbackPanel.classList.add('hidden');

  current.options.forEach((opt) => {
    const btn = document.createElement('button');
    btn.className = 'option-btn';
    btn.textContent = opt.text;
    btn.setAttribute('data-option-id', opt.id);

    btn.addEventListener('click', () => handleOptionSelect(opt.id, btn));
    optionsContainer.appendChild(btn);
  });
}

async function handleOptionSelect(optionId, selectedBtn) {
  const signal = accountRequests.signal;
  const session = state.practiceSession;
  const current = session.items[session.currentIndex];

  // Disable all option buttons
  const allBtns = optionsContainer.querySelectorAll('.option-btn');
  allBtns.forEach((b) => (b.disabled = true));
  selectedBtn.classList.add('selected');

  try {
    const res = await accountFetch('/attempt', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        item_id: current.id,
        option_id: optionId,
      }),
    });
    if (!res.ok) throw new Error('Could not save answer');
    const result = await res.json();
    if (signal.aborted) return;

    if (result.correct) {
      session.score += 1;
      selectedBtn.classList.add('correct');
      feedbackPanel.className = 'feedback-panel correct-panel';
      feedbackIcon.textContent = '✓';
      feedbackTitle.textContent = 'Correct! よくできました！';
      whyWrongRow.classList.add('hidden');
    } else {
      selectedBtn.classList.add('wrong');
      allBtns.forEach((b) => {
        if (b.getAttribute('data-option-id') === result.correct_option_id) {
          b.classList.add('correct');
        }
      });
      feedbackPanel.className = 'feedback-panel wrong-panel';
      feedbackIcon.textContent = '✗';
      feedbackTitle.textContent = 'Incorrect';
      whyWrongRow.classList.remove('hidden');
      whyWrongText.textContent = result.why_wrong || 'Selected option is grammatically incorrect.';
    }

    explanationText.textContent = result.explanation;
    btnNextQuestion.disabled = false;
    feedbackPanel.classList.remove('hidden');
  } catch (err) {
    if (signal.aborted) return;
    allBtns.forEach((button) => { button.disabled = false; });
    selectedBtn.classList.remove('selected');
    feedbackPanel.className = 'feedback-panel wrong-panel';
    feedbackIcon.textContent = '';
    feedbackTitle.textContent = 'Could not save your answer';
    whyWrongRow.classList.add('hidden');
    explanationText.textContent = 'Select an answer to try again.';
    btnNextQuestion.disabled = true;
  }
}

function handleNextQuestion() {
  const session = state.practiceSession;
  session.currentIndex += 1;
  if (session.currentIndex < session.items.length) {
    renderCurrentQuestion();
  } else {
    showSummary();
  }
}

function showSummary() {
  const session = state.practiceSession;
  practiceSessionCard.classList.add('hidden');
  practiceSummaryCard.classList.remove('hidden');

  const total = session.items.length;
  const pct = total > 0 ? Math.round((session.score / total) * 100) : 0;

  summaryScore.textContent = `${session.score}/${total}`;
  summaryAccuracy.textContent = `${pct}%`;
  summaryCount.textContent = total;
}

function resetPractice() {
  practiceSummaryCard.classList.add('hidden');
  practiceSessionCard.classList.add('hidden');
  practiceSetupCard.classList.remove('hidden');
}

// ----------------- PROFILE TAB -----------------
async function loadProfile() {
  const signal = accountRequests.signal;
  try {
    const res = await accountFetch('/profile');
    if (!res.ok) throw new Error('Could not load profile');
    const data = await res.json();
    if (signal.aborted) return;

    profileCompletedLessons.textContent = `${data.completed_lessons_count} / ${data.total_lessons_count}`;
    profileTotalAttempts.textContent = data.total_attempts;
    profileAccuracy.textContent = `${data.global_accuracy}%`;

    categoryBarsContainer.innerHTML = '';
    Object.values(data.categories).forEach((cat) => {
      const card = document.createElement('div');
      card.className = 'cat-bar-card';

      const weakPct = Math.min(100, Math.max(0, Math.round(cat.weakness * 100)));
      card.innerHTML = `
        <div class="cat-bar-header">
          <span class="cat-name">${cat.category.replace('_', ' ')}</span>
          <span class="cat-rating">${cat.rating} ± ${cat.rd}</span>
        </div>
        <div class="cat-meta">
          <span>Weakness Index: ${cat.weakness}</span>
          <span>Acc: ${cat.accuracy}% (${cat.correct_attempts}/${cat.total_attempts})</span>
        </div>
        <div class="bar-bg">
          <div class="bar-fill bar-weakness" style="width: ${weakPct}%;"></div>
        </div>
      `;
      categoryBarsContainer.appendChild(card);
    });
  } catch (err) {
    console.error('Failed to load profile', err);
  }
}
