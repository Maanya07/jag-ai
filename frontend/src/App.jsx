import { useState, useRef, useEffect } from "react";
import axios from "axios";
import { motion, AnimatePresence } from "framer-motion";
import { Send, Bot, User, Loader2 } from "lucide-react";
import "./App.css";

function App() {
  const [query, setQuery] = useState("");
  const [messages, setMessages] = useState([
    { role: "ai", text: "👋 Hello! I'm Jag AI. Ask me anything about your emails!" }
  ]);
  const [loading, setLoading] = useState(false);
  const [sources, setSources] = useState([]);
  const chatEndRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  useEffect(() => {
    if (!loading) {
      inputRef.current?.focus();
    }
  }, [loading]);

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!query.trim()) return;

    const userMessage = query.trim();
    setQuery("");

    const newMessages = [...messages, { role: "user", text: userMessage }];
    setMessages(newMessages);
    setLoading(true);
    setSources([]);

    try {
      const response = await axios.post("http://127.0.0.1:5000/chat", {
        query: userMessage,
      }, {
        timeout: 30000
      });

      setMessages([
        ...newMessages,
        { role: "ai", text: response.data.answer },
      ]);
      
      const sourcesData = response.data.sources || [];
      const formattedSources = sourcesData.map(src => 
        typeof src === 'string' ? src : src.text
      );
      setSources(formattedSources);
    } catch (error) {
      const errorMsg = error.response?.data?.error 
        || error.message 
        || "❌ Can't connect to backend. Is it running on port 5000?";
      
      setMessages([
        ...newMessages,
        { role: "ai", text: errorMsg },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const clearChat = () => {
    setMessages([
      { role: "ai", text: "✨ Chat cleared! What would you like to know?" }
    ]);
    setSources([]);
  };

  const retryLastMessage = () => {
    const lastUserMessage = messages.filter(m => m.role === "user").pop();
    if (lastUserMessage) {
      setQuery(lastUserMessage.text);
      inputRef.current?.focus();
    }
  };

  return (
    <div className="app-container">
      <header>
        <div className="header-left">
          <div className="logo">🤖</div>
          <h1>Jag AI</h1>
        </div>
        <div className="header-actions">
          <button 
            className="icon-btn" 
            onClick={retryLastMessage}
            title="Retry last question"
            disabled={loading}
          >
            🔄
          </button>
          <button 
            className="icon-btn" 
            onClick={clearChat}
            title="Clear conversation"
            disabled={loading}
          >
            🗑️
          </button>
        </div>
      </header>

      <div className="chat-window">
        <AnimatePresence>
          {messages.map((msg, index) => (
            <motion.div
              key={index}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.3 }}
              className={`message ${msg.role}`}
            >
              <div className="icon">
                {msg.role === "ai" ? <Bot size={20} /> : <User size={20} />}
              </div>
              <div className="bubble">
                <p>{msg.text}</p>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>

        {loading && (
          <motion.div 
            className="message ai"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
          >
            <div className="icon">
              <Loader2 className="spin" size={20} />
            </div>
            <div className="bubble">
              <p>Searching your emails...</p>
            </div>
          </motion.div>
        )}
        
        <div ref={chatEndRef} />
      </div>

      <AnimatePresence>
        {sources.length > 0 && (
          <motion.div 
            className="sources-panel"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.3 }}
          >
            <div className="sources-header">
              <span>🔍 Sources ({sources.length})</span>
            </div>
            {sources.map((src, i) => (
              <motion.div 
                key={i} 
                className="source-box"
                initial={{ x: -20, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                transition={{ delay: i * 0.1 }}
              >
                {src}
              </motion.div>
            ))}
          </motion.div>
        )}
      </AnimatePresence>

      <form onSubmit={handleSearch} className="input-area">
        <input
          ref={inputRef}
          type="text"
          placeholder="Ask me anything about your emails..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          disabled={loading}
          autoFocus
        />
        <button type="submit" disabled={loading || !query.trim()}>
          {loading ? <Loader2 className="spin" size={20} /> : <Send size={20} />}
        </button>
      </form>
    </div>
  );
}

export default App;