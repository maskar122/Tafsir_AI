
import { useState, useRef, useEffect } from "react";
import {
  BookOpen,
  Send,
  Plus,
  MessageCircle,
  Sparkles,
  BookMarked,
  ChevronDown,
  ChevronUp,
  LoaderCircle,
  ShieldCheck,
  Menu,
  X,
  Copy,
  Check,
} from "lucide-react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000/api/ask";

const suggestions = [
  "ما شروط صحة الوضوء؟",
  "ما نواقض الوضوء؟",
  "على من يجب الوضوء ومتى يجب؟",
  "ما أقسام الطهارة؟",
];

function App() {
  const [messages, setMessages] = useState([]);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [error, setError] = useState("");
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function sendQuestion(text = question) {
    const cleanQuestion = text.trim();

    if (!cleanQuestion || loading) return;

    setError("");
    setQuestion("");
    setMessages((previous) => [
      ...previous,
      {
        id: Date.now(),
        role: "user",
        content: cleanQuestion,
      },
    ]);

    setLoading(true);

    try {
      const response = await fetch(API_URL, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          question: cleanQuestion,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(
          errorData.detail || `حدث خطأ من الخادم (${response.status})`
        );
      }

      const data = await response.json();

      if (!data.success) {
        throw new Error("لم نتمكن من معالجة السؤال.");
      }

      setMessages((previous) => [
        ...previous,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: data.answer || "لم يتم العثور على إجابة.",
          pages: data.pages || [],
          sources: data.sources || [],
          rejected: data.rejected ?? false,
        },
      ]);
    } catch (err) {
      setError(
        err.message.includes("Failed to fetch")
          ? "تعذر الاتصال بالخادم. تأكد من تشغيل FastAPI على المنفذ 8000."
          : err.message
      );
    } finally {
      setLoading(false);
      inputRef.current?.focus();
    }
  }

  function startNewChat() {
    setMessages([]);
    setError("");
    setQuestion("");
    setSidebarOpen(false);
    inputRef.current?.focus();
  }

  function handleKeyDown(event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      sendQuestion();
    }
  }

  return (
    <div className="app-container" dir="rtl">
      {sidebarOpen && (
        <div
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`}>
        <div className="sidebar-header">
          <div className="brand">
            <div className="brand-icon">
              <BookOpen size={23} />
            </div>
            <div className="brand-text">
              <h1>تفسير AI</h1>
              <span>مساعد فقهي من الكتاب</span>
            </div>
          </div>

          <button
            className="icon-button mobile-close"
            onClick={() => setSidebarOpen(false)}
            aria-label="إغلاق القائمة"
          >
            <X size={20} />
          </button>
        </div>

        <button className="new-chat-button" onClick={startNewChat}>
          <Plus size={19} />
          <span>محادثة جديدة</span>
        </button>

        <div className="sidebar-section">
          <span className="sidebar-label">المحادثات</span>

          {messages.length > 0 ? (
            <button className="history-item">
              <MessageCircle size={17} />
              <span>المحادثة الحالية</span>
            </button>
          ) : (
            <div className="empty-history">
              <MessageCircle size={20} />
              <span>لا توجد محادثات سابقة</span>
            </div>
          )}
        </div>

        <div className="sidebar-bottom">
          <div className="book-info">
            <div className="book-info-icon">
              <BookMarked size={19} />
            </div>
            <div>
              <strong>المصدر المعتمد</strong>
              <span>الفقه الميسر</span>
            </div>
          </div>

          <div className="sidebar-status">
            <span className="status-dot" />
            <span>مساعد متخصص في محتوى الكتاب</span>
          </div>
        </div>
      </aside>

      <main className="main-content">
        <header className="topbar">
          <div className="topbar-right">
            <button
              className="icon-button mobile-menu"
              onClick={() => setSidebarOpen(true)}
              aria-label="فتح القائمة"
            >
              <Menu size={21} />
            </button>

            <div className="mobile-brand-icon">
              <BookOpen size={21} />
            </div>

            <div className="topbar-title">
              <strong>المساعد الفقهي</strong>
              <span>الفقه الميسر في ضوء الكتاب والسنة</span>
            </div>
          </div>

          <div className="verified-label">
            <ShieldCheck size={16} />
            <span>إجابات مستندة إلى الكتاب</span>
          </div>
        </header>

        <section className="chat-area">
          {messages.length === 0 ? (
            <div className="welcome-screen">
              <div className="welcome-icon">
                <BookOpen size={34} strokeWidth={1.6} />
                <div className="welcome-sparkle">
                  <Sparkles size={16} />
                </div>
              </div>

              <div className="welcome-heading">
                <span className="welcome-eyebrow">مرحباً بك في تفسير AI</span>
                <h2>
                  اسأل عن الفقه،
                  <br />
                  <span>من الكتاب مباشرة.</span>
                </h2>
                <p>
                  مساعد ذكي للإجابة عن الأسئلة الفقهية اعتماداً على محتوى كتاب
                  الفقه الميسر، مع إظهار الصفحات والمصادر المسترجعة.
                </p>
              </div>

              <div className="suggestions-container">
                <div className="suggestions-title">
                  <Sparkles size={15} />
                  <span>جرّب أن تسأل</span>
                </div>

                <div className="suggestions-grid">
                  {suggestions.map((item) => (
                    <button
                      key={item}
                      className="suggestion-card"
                      onClick={() => sendQuestion(item)}
                      disabled={loading}
                    >
                      <span>{item}</span>
                      <Send size={15} />
                    </button>
                  ))}
                </div>
              </div>
            </div>
          ) : (
            <div className="messages-list">
              {messages.map((message) => (
                <MessageBubble key={message.id} message={message} />
              ))}

              {loading && (
                <div className="message-row assistant-row">
                  <div className="assistant-avatar">
                    <BookOpen size={18} />
                  </div>
                  <div className="typing-indicator">
                    <LoaderCircle size={17} className="spin" />
                    <span>جاري البحث في الكتاب وتجهيز الإجابة...</span>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}

          {error && (
            <div className="error-message">
              <span>{error}</span>
              <button onClick={() => setError("")}>إغلاق</button>
            </div>
          )}
        </section>

        <footer className="composer-area">
          <div className="composer-box">
            <textarea
              ref={inputRef}
              value={question}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="اكتب سؤالك الفقهي هنا..."
              rows={1}
              disabled={loading}
            />

            <button
              className="send-button"
              onClick={() => sendQuestion()}
              disabled={!question.trim() || loading}
              aria-label="إرسال السؤال"
            >
              {loading ? (
                <LoaderCircle size={19} className="spin" />
              ) : (
                <Send size={19} />
              )}
            </button>
          </div>

          <div className="composer-disclaimer">
            <ShieldCheck size={13} />
            <span>
              تتم الإجابة بالاعتماد على محتوى الكتاب فقط، وقد لا تتوفر إجابة
              لبعض الأسئلة.
            </span>
          </div>
        </footer>
      </main>
    </div>
  );
}

function MessageBubble({ message }) {
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [copied, setCopied] = useState(false);

  const isAssistant = message.role === "assistant";

  async function copyAnswer() {
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className={`message-row ${isAssistant ? "assistant-row" : "user-row"}`}>
      {isAssistant && (
        <div className="assistant-avatar">
          <BookOpen size={18} />
        </div>
      )}

      <div className={`message-content ${isAssistant ? "assistant-content" : "user-content"}`}>
        <div className="message-role">
          {isAssistant ? "تفسير AI" : "أنت"}
        </div>

        <div className="message-text">{message.content}</div>

        {isAssistant && (
          <>
            {message.pages?.length > 0 && (
              <div className="source-pages">
                <BookMarked size={15} />
                <span>الصفحات:</span>
                {message.pages.map((page, index) => (
                  <span className="page-chip" key={`${page}-${index}`}>
                    {page}
                  </span>
                ))}
              </div>
            )}

            {message.sources?.length > 0 && (
              <div className="sources-container">
                <button
                  className="sources-toggle"
                  onClick={() => setSourcesOpen(!sourcesOpen)}
                >
                  <BookOpen size={15} />
                  <span>
                    عرض النصوص المسترجعة ({message.sources.length})
                  </span>
                  {sourcesOpen ? (
                    <ChevronUp size={16} />
                  ) : (
                    <ChevronDown size={16} />
                  )}
                </button>

                {sourcesOpen && (
                  <div className="sources-list">
                    {message.sources.map((source, index) => (
                      <div className="source-card" key={source.chunk_id || index}>
                        <div className="source-card-header">
                          <strong>صفحة {source.page_number}</strong>
                          <span>
                            {source.chunk_id || `المصدر ${index + 1}`}
                          </span>
                        </div>
                        <p>{source.text}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}

            <div className="message-actions">
              <button onClick={copyAnswer} title="نسخ الإجابة">
                {copied ? <Check size={15} /> : <Copy size={15} />}
                <span>{copied ? "تم النسخ" : "نسخ الإجابة"}</span>
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

export default App;
