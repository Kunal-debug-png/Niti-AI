// Global state
let prospects = [];
let commentsPosted = 0;

// DOM elements
const crawlBtn = document.getElementById('crawlBtn');
const sendReminderBtn = document.getElementById('sendReminderBtn');
const downloadBtn = document.getElementById('downloadBtn');
const selectAllCheckbox = document.getElementById('selectAllCheckbox');
const selectedCountEl = document.getElementById('selectedCount');
const loadingSpinner = document.getElementById('loadingSpinner');
const prospectsTable = document.getElementById('prospectsTable');
const prospectsBody = document.getElementById('prospectsBody');
const emptyState = document.getElementById('emptyState');
const totalProspectsEl = document.getElementById('totalProspects');
const commentsPostedEl = document.getElementById('commentsPosted');
const tooltip = document.getElementById('tooltip');

// Initialize
document.addEventListener('DOMContentLoaded', function() {
    updateStats();
    showEmptyState();
    
    // Add event listeners
    crawlBtn.addEventListener('click', findProspects);
    downloadBtn.addEventListener('click', downloadCSV);
    sendReminderBtn.addEventListener('click', sendReminder);
    selectAllCheckbox.addEventListener('change', handleSelectAllChange);
    
    // Setup tooltip functionality
    setupTooltip();
});

// Find new prospects
async function findProspects() {
    showLoading(true);
    crawlBtn.disabled = true;
    crawlBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Searching...';
    
    try {
        const response = await fetch('/crawl', {
            method: 'GET',
            headers: {
                'Content-Type': 'application/json',
            }
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.processed && data.processed.length > 0) {
            prospects = data.processed;
            renderProspects();
            hideEmptyState();
        } else {
            showEmptyState();
            showNotification('No prospects found this time. Try again later!', 'info');
        }
        
        updateStats();
        
    } catch (error) {
        console.error('Error finding prospects:', error);
        showNotification('Error finding prospects. Please try again.', 'error');
        showEmptyState();
    } finally {
        showLoading(false);
        crawlBtn.disabled = false;
        crawlBtn.innerHTML = '<i class="fas fa-search"></i> Find New Prospects';
    }
}

// Render prospects table
function renderProspects() {
    prospectsBody.innerHTML = '';
    
    // Sort prospects by relevance score in descending order (high relevance on top)
    const sortedProspects = [...prospects].sort((a, b) => {
        const scoreA = a.nvidia_analysis?.relevance_score || 0;
        const scoreB = b.nvidia_analysis?.relevance_score || 0;
        return scoreB - scoreA; // Descending order
    });
    
    sortedProspects.forEach((prospect, index) => {
        const row = createProspectRow(prospect, index + 1);
        prospectsBody.appendChild(row);
    });
    
    prospectsTable.style.display = 'table';
    
    // Show download button when we have prospects
    if (prospects.length > 0) {
        downloadBtn.style.display = 'inline-block';
    }
    
    // Initialize checkboxes after rendering
    initializeCheckboxes();
}

// Create a prospect table row
function createProspectRow(prospect, serial) {
    const row = document.createElement('tr');
    row.dataset.postId = prospect.post_id;
    
    // Checkbox cell
    const checkboxCell = document.createElement('td');
    checkboxCell.className = 'checkbox-col';
    
    const relevanceScore = prospect.nvidia_analysis.relevance_score || 0;
    const isHighRelevance = relevanceScore >= 0.85;
    
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.dataset.postId = prospect.post_id;
    checkbox.checked = isHighRelevance;
    checkbox.disabled = isHighRelevance;
    
    if (isHighRelevance) {
        checkbox.classList.add('locked');
        checkboxCell.classList.add('locked');
        checkboxCell.title = 'High relevance (≥85%) - Auto-selected';
    } else {
        // Add event listener for count update
        checkbox.addEventListener('change', function() {
            updateSelectedCount();
        });
        checkboxCell.title = 'Click to select for reminder';
    }
    
    checkboxCell.appendChild(checkbox);
    row.appendChild(checkboxCell);
    
    // Serial number
    const serialCell = document.createElement('td');
    serialCell.className = 'serial-col';
    serialCell.textContent = serial;
    row.appendChild(serialCell);
    
    // Content cell
    const contentCell = document.createElement('td');
    contentCell.className = 'content-cell';
    
    const fullContent = `${prospect.title || ''}\n${prospect.content || ''}`.trim();
    const truncatedContent = truncateText(fullContent, 150);
    
    contentCell.innerHTML = `
        <div class="content-preview" data-full-content="${escapeHtml(fullContent)}">
            ${escapeHtml(truncatedContent)}
        </div>
        <div class="post-meta">
            <div class="meta-item">
                <i class="fab fa-reddit"></i>
                <span>r/${prospect.community}</span>
            </div>
            <div class="meta-item">
                <i class="fas fa-user"></i>
                <span>${prospect.author || 'Unknown'}</span>
            </div>
            <div class="meta-item">
                <i class="fas fa-chart-line"></i>
                <span class="relevance-score">${(prospect.nvidia_analysis.relevance_score * 100).toFixed(0)}%</span>
            </div>
            <div class="meta-item reddit-link">
                <a href="${prospect.link || '#'}" target="_blank" rel="noopener noreferrer" class="reddit-link-btn">
                    <i class="fas fa-external-link-alt"></i>
                    <span>View on Reddit</span>
                </a>
            </div>
        </div>
    `;
    row.appendChild(contentCell);
    
    // Suggestion cell
    const suggestionCell = document.createElement('td');
    suggestionCell.className = 'suggestion-cell';
    
    const suggestion = prospect.nvidia_analysis.engagement_suggestion || 'No suggestion available';
    suggestionCell.innerHTML = `
        <div class="suggestion-text">
            ${escapeHtml(suggestion)}
        </div>
    `;
    row.appendChild(suggestionCell);
    
    // Action cell
    const actionCell = document.createElement('td');
    actionCell.className = 'action-col';
    actionCell.style.textAlign = 'center';
    
    const commentBtn = document.createElement('button');
    commentBtn.className = 'comment-btn';
    commentBtn.innerHTML = '<i class="fas fa-comment"></i> Comment';
    commentBtn.dataset.postId = prospect.post_id;
    commentBtn.dataset.suggestion = suggestion;
    commentBtn.addEventListener('click', () => showCommentEditor(commentBtn, prospect.post_id, suggestion, actionCell));
    
    actionCell.appendChild(commentBtn);
    row.appendChild(actionCell);
    
    return row;
}

// Post comment to Reddit
async function postComment(button, postId, commentText) {
    // Disable button and show loading state
    button.disabled = true;
    button.classList.add('commenting');
    button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Posting...';
    
    try {
        const response = await fetch('/comment', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                post_id: postId,
                comment_text: commentText
            })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === 'success') {
            // Success - update button state
            button.classList.remove('commenting');
            button.classList.add('commented');
            button.innerHTML = '<i class="fas fa-check"></i> Posted';
            button.disabled = true;
            
            commentsPosted++;
            updateStats();
            
            showNotification('Comment posted successfully!', 'success');
        } else {
            throw new Error(data.detail || 'Failed to post comment');
        }
        
    } catch (error) {
        console.error('Error posting comment:', error);
        
        // Reset button state
        button.disabled = false;
        button.classList.remove('commenting');
        button.innerHTML = '<i class="fas fa-comment"></i> Comment';
        
        showNotification(`Failed to post comment: ${error.message}`, 'error');
    }
}

// Show comment editor for editing before posting
function showCommentEditor(button, postId, suggestedComment, actionCell) {
    // Hide the original button temporarily
    button.style.display = 'none';
    
    // Create comment editor container
    const editorContainer = document.createElement('div');
    editorContainer.className = 'comment-editor';
    editorContainer.innerHTML = `
        <div class="comment-editor-wrapper">
            <textarea class="comment-textarea" placeholder="Edit your comment before posting..." rows="4">${escapeHtml(suggestedComment)}</textarea>
            <div class="comment-editor-buttons">
                <button class="btn-post" type="button">
                    <i class="fas fa-paper-plane"></i> Post Comment
                </button>
                <button class="btn-cancel" type="button">
                    <i class="fas fa-times"></i> Cancel
                </button>
            </div>
            <div class="comment-counter">
                <span class="counter">0</span>/500 characters
            </div>
        </div>
    `;
    
    // Insert editor after the button
    actionCell.appendChild(editorContainer);
    
    // Get references to editor elements
    const textarea = editorContainer.querySelector('.comment-textarea');
    const postBtn = editorContainer.querySelector('.btn-post');
    const cancelBtn = editorContainer.querySelector('.btn-cancel');
    const counter = editorContainer.querySelector('.counter');
    
    // Update character counter
    function updateCounter() {
        const length = textarea.value.length;
        counter.textContent = length;
        counter.parentElement.style.color = length > 500 ? '#e74c3c' : '#6c757d';
        postBtn.disabled = length === 0 || length > 500;
    }
    
    // Initialize counter
    updateCounter();
    
    // Event listeners
    textarea.addEventListener('input', updateCounter);
    
    // Auto-resize textarea
    textarea.addEventListener('input', function() {
        this.style.height = 'auto';
        this.style.height = Math.min(this.scrollHeight, 200) + 'px';
    });
    
    // Post button click
    postBtn.addEventListener('click', async () => {
        const commentText = textarea.value.trim();
        if (!commentText || commentText.length > 500) {
            showNotification('Please enter a valid comment (1-500 characters)', 'error');
            return;
        }
        
        // Hide editor and show original button for posting
        editorContainer.style.display = 'none';
        button.style.display = 'inline-block';
        
        // Post the comment
        await postComment(button, postId, commentText);
        
        // Remove editor
        editorContainer.remove();
    });
    
    // Cancel button click
    cancelBtn.addEventListener('click', () => {
        editorContainer.remove();
        button.style.display = 'inline-block';
    });
    
    // Focus on textarea and select the text for easy editing
    textarea.focus();
    textarea.select();
    
    // Close editor on Escape key
    textarea.addEventListener('keydown', (e) => {
        if (e.key === 'Escape') {
            cancelBtn.click();
        }
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) {
            postBtn.click();
        }
    });
}

// Utility functions
function truncateText(text, maxLength) {
    if (text.length <= maxLength) return text;
    return text.substring(0, maxLength) + '...';
}

function escapeHtml(unsafe) {
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function showLoading(show) {
    loadingSpinner.style.display = show ? 'block' : 'none';
}

function showEmptyState() {
    emptyState.style.display = 'block';
    prospectsTable.style.display = 'none';
    // Hide download button when no prospects
    downloadBtn.style.display = 'none';
}

function hideEmptyState() {
    emptyState.style.display = 'none';
    prospectsTable.style.display = 'table';
}

function updateStats() {
    totalProspectsEl.textContent = prospects.length;
    commentsPostedEl.textContent = commentsPosted;
}

// Tooltip functionality
function setupTooltip() {
    let tooltipTimeout;
    let currentHoverElement = null;
    let isOverTooltip = false;
    
    // Mouse enter event - show tooltip
    document.addEventListener('mouseenter', function(e) {
        if (e.target.classList.contains('content-preview')) {
            clearTimeout(tooltipTimeout);
            currentHoverElement = e.target;
            
            const fullContent = e.target.dataset.fullContent;
            if (fullContent && fullContent !== e.target.textContent.replace('...', '')) {
                tooltip.innerHTML = escapeHtml(fullContent);
                showTooltip(e.target);
            }
        }
    }, true);
    
    // Mouse leave event - hide tooltip with delay
    document.addEventListener('mouseleave', function(e) {
        if (e.target.classList.contains('content-preview')) {
            currentHoverElement = null;
            tooltipTimeout = setTimeout(() => {
                // Only hide if not hovering over tooltip
                if (!isOverTooltip) {
                    hideTooltip();
                }
            }, 200); // Reduced delay for better responsiveness
        }
    }, true);
    
    // Tooltip hover events
    if (tooltip) {
        tooltip.addEventListener('mouseenter', function() {
            isOverTooltip = true;
            clearTimeout(tooltipTimeout);
        });
        
        tooltip.addEventListener('mouseleave', function() {
            isOverTooltip = false;
            tooltipTimeout = setTimeout(() => {
                hideTooltip();
            }, 200);
        });
    }
    
    // Hide tooltip when clicking elsewhere or scrolling
    document.addEventListener('click', function(e) {
        if (!tooltip.contains(e.target) && !e.target.classList.contains('content-preview')) {
            hideTooltip();
        }
    });
    
    document.addEventListener('scroll', function() {
        if (tooltip.classList.contains('visible')) {
            hideTooltip();
        }
    }, true);
}

// Check if mouse is in the general tooltip area
function isMouseOverTooltipArea(element) {
    if (!element || !tooltip.classList.contains('visible')) {
        return false;
    }
    
    const elementRect = element.getBoundingClientRect();
    const tooltipRect = tooltip.getBoundingClientRect();
    
    // Create an expanded area that includes both element and tooltip
    const expandedArea = {
        left: Math.min(elementRect.left, tooltipRect.left) - 10,
        right: Math.max(elementRect.right, tooltipRect.right) + 10,
        top: Math.min(elementRect.top, tooltipRect.top) - 10,
        bottom: Math.max(elementRect.bottom, tooltipRect.bottom) + 10
    };
    
    // Get current mouse position (if available)
    // This is a fallback check - not always reliable
    return false; // Simplified for now
}

function showTooltip(element) {
    const rect = element.getBoundingClientRect();
    const tooltipWidth = 350;
    const tooltipHeight = 200;
    const offset = 10;
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;
    
    // Clear existing positioning classes
    tooltip.classList.remove('above', 'below');
    
    // Calculate initial position above the element
    let left = rect.left + (rect.width / 2) - (tooltipWidth / 2);
    let top = rect.top - tooltipHeight - offset;
    let showingBelow = false;
    
    // Adjust horizontal position if tooltip goes off screen
    if (left < 10) {
        left = 10;
    } else if (left + tooltipWidth > viewportWidth - 10) {
        left = viewportWidth - tooltipWidth - 10;
    }
    
    // If tooltip would go above viewport, show it below the element
    if (top < 10) {
        top = rect.bottom + offset;
        showingBelow = true;
        
        // If showing below would go off bottom of screen, position it in the middle
        if (top + tooltipHeight > viewportHeight - 10) {
            top = Math.max(10, (viewportHeight - tooltipHeight) / 2);
            showingBelow = false; // No arrow when positioned in middle
        }
    }
    
    // Ensure tooltip stays within viewport bounds
    if (top + tooltipHeight > viewportHeight - 10) {
        top = viewportHeight - tooltipHeight - 10;
    }
    
    // Add appropriate arrow class
    if (showingBelow) {
        tooltip.classList.add('below');
    } else if (top === rect.top - tooltipHeight - offset) {
        tooltip.classList.add('above');
    }
    
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${top}px`;
    tooltip.classList.add('visible');
}

function hideTooltip() {
    tooltip.classList.remove('visible');
}

// Show notifications
function showNotification(message, type = 'info') {
    // Create notification element
    const notification = document.createElement('div');
    notification.className = `notification notification-${type}`;
    notification.innerHTML = `
        <i class="fas fa-${getNotificationIcon(type)}"></i>
        <span>${message}</span>
    `;
    
    // Style the notification
    Object.assign(notification.style, {
        position: 'fixed',
        top: '20px',
        right: '20px',
        backgroundColor: getNotificationColor(type),
        color: 'white',
        padding: '15px 20px',
        borderRadius: '8px',
        boxShadow: '0 5px 15px rgba(0, 0, 0, 0.2)',
        zIndex: '1001',
        display: 'flex',
        alignItems: 'center',
        gap: '10px',
        fontSize: '0.9rem',
        maxWidth: '400px',
        opacity: '0',
        transform: 'translateX(100%)',
        transition: 'all 0.3s ease'
    });
    
    document.body.appendChild(notification);
    
    // Animate in
    setTimeout(() => {
        notification.style.opacity = '1';
        notification.style.transform = 'translateX(0)';
    }, 100);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        notification.style.opacity = '0';
        notification.style.transform = 'translateX(100%)';
        setTimeout(() => {
            if (notification.parentNode) {
                notification.parentNode.removeChild(notification);
            }
        }, 300);
    }, 5000);
}

function getNotificationIcon(type) {
    const icons = {
        success: 'check-circle',
        error: 'exclamation-circle',
        info: 'info-circle',
        warning: 'exclamation-triangle'
    };
    return icons[type] || 'info-circle';
}

function getNotificationColor(type) {
    const colors = {
        success: '#4caf50',
        error: '#f44336',
        info: '#2196f3',
        warning: '#ff9800'
    };
    return colors[type] || '#2196f3';
}

// Download CSV function
async function downloadCSV() {
    downloadBtn.disabled = true;
    downloadBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Downloading...';
    
    try {
        const response = await fetch('/download-csv', {
            method: 'GET'
        });
        
        if (!response.ok) {
            const errorData = await response.json();
            throw new Error(errorData.detail || 'Download failed');
        }
        
        // Get the filename from Content-Disposition header or use default
        const contentDisposition = response.headers.get('Content-Disposition');
        let filename = 'reddit_prospects.csv';
        if (contentDisposition) {
            const matches = contentDisposition.match(/filename=(.+)/);
            if (matches && matches[1]) {
                filename = matches[1];
            }
        }
        
        // Create blob and download
        const blob = await response.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = filename;
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        window.URL.revokeObjectURL(url);
        
        showNotification(`CSV downloaded successfully (${prospects.length} prospects)`, 'success');
        
    } catch (error) {
        console.error('Error downloading CSV:', error);
        showNotification(`Failed to download CSV: ${error.message}`, 'error');
    } finally {
        downloadBtn.disabled = false;
        downloadBtn.innerHTML = '<i class="fas fa-download"></i> Download CSV';
    }
}

// Checkbox management functions
function updateSelectedCount() {
    const checkboxes = document.querySelectorAll('tbody input[type="checkbox"]');
    const selectedCount = Array.from(checkboxes).filter(cb => cb.checked).length;
    
    selectedCountEl.textContent = selectedCount;
    
    // Show/hide send reminder button
    if (selectedCount > 0) {
        sendReminderBtn.style.display = 'inline-block';
    } else {
        sendReminderBtn.style.display = 'none';
    }
    
    // Update select all checkbox state
    updateSelectAllState();
}

function updateSelectAllState() {
    const checkboxes = document.querySelectorAll('tbody input[type="checkbox"]:not(:disabled)');
    const checkedBoxes = document.querySelectorAll('tbody input[type="checkbox"]:checked:not(:disabled)');
    
    if (checkboxes.length === 0) {
        selectAllCheckbox.indeterminate = false;
        selectAllCheckbox.checked = false;
        return;
    }
    
    if (checkedBoxes.length === 0) {
        selectAllCheckbox.indeterminate = false;
        selectAllCheckbox.checked = false;
    } else if (checkedBoxes.length === checkboxes.length) {
        selectAllCheckbox.indeterminate = false;
        selectAllCheckbox.checked = true;
    } else {
        selectAllCheckbox.indeterminate = true;
        selectAllCheckbox.checked = false;
    }
}

function handleSelectAllChange() {
    const checkboxes = document.querySelectorAll('tbody input[type="checkbox"]:not(:disabled)');
    const shouldCheck = selectAllCheckbox.checked;
    
    checkboxes.forEach(checkbox => {
        if (!checkbox.disabled) {
            checkbox.checked = shouldCheck;
        }
    });
    
    updateSelectedCount();
}

// Initialize checkboxes when prospects are rendered
function initializeCheckboxes() {
    // Update count after a short delay to ensure DOM is ready
    setTimeout(() => {
        updateSelectedCount();
    }, 100);
}

// Send reminder function
async function sendReminder() {
    const checkboxes = document.querySelectorAll('tbody input[type="checkbox"]:checked');
    const selectedPostIds = Array.from(checkboxes).map(cb => cb.dataset.postId);
    
    if (selectedPostIds.length === 0) {
        showNotification('No prospects selected for reminder', 'warning');
        return;
    }
    
    // Disable button and show loading
    sendReminderBtn.disabled = true;
    const originalText = sendReminderBtn.innerHTML;
    sendReminderBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Sending...';
    
    try {
        const response = await fetch('/send-reminder', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                selected_post_ids: selectedPostIds,
                message: `Follow up on these ${selectedPostIds.length} prospects`
            })
        });
        
        const data = await response.json();
        
        if (response.ok && data.status === 'success') {
            showNotification(
                `✅ Reminder sent successfully! ${data.prospects_count} prospects sent to Slack for follow-up.`, 
                'success'
            );
        } else {
            throw new Error(data.detail || 'Failed to send reminder');
        }
        
    } catch (error) {
        console.error('Error sending reminder:', error);
        showNotification(`Failed to send reminder: ${error.message}`, 'error');
    } finally {
        sendReminderBtn.disabled = false;
        sendReminderBtn.innerHTML = originalText;
    }
}
