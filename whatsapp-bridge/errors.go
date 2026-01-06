package main

import (
	"fmt"
)

// AppError represents an application error with a code and message
type AppError struct {
	Code    string
	Message string
	Err     error
}

// Error returns the error message
func (e *AppError) Error() string {
	if e.Err != nil {
		return fmt.Sprintf("[%s] %s: %v", e.Code, e.Message, e.Err)
	}
	return fmt.Sprintf("[%s] %s", e.Code, e.Message)
}

// Unwrap returns the underlying error
func (e *AppError) Unwrap() error {
	return e.Err
}

// Error codes
const (
	ErrCodeDatabase       = "DATABASE_ERROR"
	ErrCodeConfig         = "CONFIG_ERROR"
	ErrCodeValidation     = "VALIDATION_ERROR"
	ErrCodeNotFound       = "NOT_FOUND"
	ErrCodeWhatsApp       = "WHATSAPP_ERROR"
	ErrCodeMedia          = "MEDIA_ERROR"
	ErrCodeNetwork        = "NETWORK_ERROR"
	ErrCodeAuthentication = "AUTH_ERROR"
)

// NewDatabaseError creates a new database error
func NewDatabaseError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeDatabase,
		Message: message,
		Err:     err,
	}
}

// NewConfigError creates a new configuration error
func NewConfigError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeConfig,
		Message: message,
		Err:     err,
	}
}

// NewValidationError creates a new validation error
func NewValidationError(message string) *AppError {
	return &AppError{
		Code:    ErrCodeValidation,
		Message: message,
	}
}

// NewNotFoundError creates a new not found error
func NewNotFoundError(message string) *AppError {
	return &AppError{
		Code:    ErrCodeNotFound,
		Message: message,
	}
}

// NewWhatsAppError creates a new WhatsApp error
func NewWhatsAppError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeWhatsApp,
		Message: message,
		Err:     err,
	}
}

// NewMediaError creates a new media error
func NewMediaError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeMedia,
		Message: message,
		Err:     err,
	}
}

// NewNetworkError creates a new network error
func NewNetworkError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeNetwork,
		Message: message,
		Err:     err,
	}
}

// NewAuthenticationError creates a new authentication error
func NewAuthenticationError(message string, err error) *AppError {
	return &AppError{
		Code:    ErrCodeAuthentication,
		Message: message,
		Err:     err,
	}
}
