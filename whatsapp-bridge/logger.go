package main

import (
	"fmt"
	"io"
	"os"
	"sync"
	"time"
)

// LogLevel represents the severity level of a log message
type LogLevel int

const (
	LevelDebug LogLevel = iota
	LevelInfo
	LevelWarn
	LevelError
)

// String returns the string representation of the log level
func (l LogLevel) String() string {
	switch l {
	case LevelDebug:
		return "DEBUG"
	case LevelInfo:
		return "INFO"
	case LevelWarn:
		return "WARN"
	case LevelError:
		return "ERROR"
	default:
		return "UNKNOWN"
	}
}

// Logger is a structured logger for the WhatsApp bridge
type Logger struct {
	mu       sync.Mutex
	out      io.Writer
	module   string
	minLevel LogLevel
	quiet    bool
}

// NewLogger creates a new logger instance
func NewLogger(module string, level string, quiet bool) *Logger {
	minLevel := LevelInfo
	switch level {
	case "DEBUG":
		minLevel = LevelDebug
	case "INFO":
		minLevel = LevelInfo
	case "WARN":
		minLevel = LevelWarn
	case "ERROR":
		minLevel = LevelError
	}

	return &Logger{
		out:      os.Stdout,
		module:   module,
		minLevel: minLevel,
		quiet:    quiet,
	}
}

// log logs a message at the specified level
func (l *Logger) log(level LogLevel, format string, args ...interface{}) {
	if level < l.minLevel {
		return
	}

	l.mu.Lock()
	defer l.mu.Unlock()

	timestamp := time.Now().Format("2006-01-02 15:04:05")
	message := fmt.Sprintf(format, args...)

	fmt.Fprintf(l.out, "[%s] [%s] [%s] %s\n", timestamp, level, l.module, message)
}

// Debugf logs a debug message
func (l *Logger) Debugf(format string, args ...interface{}) {
	l.log(LevelDebug, format, args...)
}

// Infof logs an info message
func (l *Logger) Infof(format string, args ...interface{}) {
	l.log(LevelInfo, format, args...)
}

// Warnf logs a warning message
func (l *Logger) Warnf(format string, args ...interface{}) {
	l.log(LevelWarn, format, args...)
}

// Errorf logs an error message
func (l *Logger) Errorf(format string, args ...interface{}) {
	l.log(LevelError, format, args...)
}

// Sub returns a new logger with a different module name
func (l *Logger) Sub(module string) *Logger {
	return &Logger{
		out:      l.out,
		module:   l.module + "/" + module,
		minLevel: l.minLevel,
		quiet:    l.quiet,
	}
}

// WithModule returns a new logger with a different module name
func (l *Logger) WithModule(module string) *Logger {
	return &Logger{
		out:      l.out,
		module:   module,
		minLevel: l.minLevel,
		quiet:    l.quiet,
	}
}

// Chmod does nothing for this logger (required by interface)
func (l *Logger) Chmod(perm os.FileMode) {}

// Close does nothing for this logger (required by interface)
func (l *Logger) Close() error {
	return nil
}
