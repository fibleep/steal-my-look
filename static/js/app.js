
const elements = {
    uploadArea: document.getElementById('upload-area'),
    fileInput: document.getElementById('file-input'),
    imageContainer: document.getElementById('image-container'),
    previewImage: document.getElementById('preview-image'),
    boundingBoxes: document.getElementById('bounding-boxes'),
    analyzeBtn: document.getElementById('analyze-btn'),
    analyzeSection: document.getElementById('analyze-section'),
    loading: document.getElementById('loading'),
    resultsSection: document.getElementById('results-section'),
    chatMessages: document.getElementById('chat-messages'),
    chatInput: document.getElementById('chat-input'),
    sendBtn: document.getElementById('send-btn'),
    equipmentSlots: {
        head: document.getElementById('slot-head'),
        torso: document.getElementById('slot-torso'),
        legs: document.getElementById('slot-legs'),
        feet: document.getElementById('slot-feet'),
        watch: document.getElementById('slot-watch'),
        belt: document.getElementById('slot-belt'),
        bag: document.getElementById('slot-bag'),
        acc: document.getElementById('slot-acc')
    },
    // Style Meter elements
    swagOverlay: document.getElementById('swag-overlay'),
    swagGlitchText: document.getElementById('swag-glitch-text'),
    swagRingFill: document.getElementById('swag-ring-fill'),
    swagScoreNumber: document.getElementById('swag-score-number'),
    swagLabel: document.getElementById('swag-label'),
    swagComment: document.getElementById('swag-comment')
};

const state = {
    cart: [],
    chatHistory: []
};


elements.uploadArea.addEventListener('click', () => elements.fileInput.click());
elements.uploadArea.addEventListener('dragover', handleDragOver);
elements.uploadArea.addEventListener('dragleave', handleDragLeave);
elements.uploadArea.addEventListener('drop', handleDrop);
elements.fileInput.addEventListener('change', handleFileSelect);
elements.analyzeBtn.addEventListener('click', analyzeImage);
elements.sendBtn.addEventListener('click', sendChatMessage);
elements.chatInput.addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendChatMessage();
});


function handleDragOver(e) {
    e.preventDefault();
    elements.uploadArea.classList.add('dragover');
}

function handleDragLeave() {
    elements.uploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    elements.uploadArea.classList.remove('dragover');
    if (e.dataTransfer.files.length > 0) {
        handleFile(e.dataTransfer.files[0]);
    }
}

function handleFileSelect(e) {
    if (e.target.files.length > 0) {
        handleFile(e.target.files[0]);
    }
}

let selectedFile = null;

function handleFile(file) {
    if (!file.type.startsWith('image/')) {
        alert('Invalid file type.');
        return;
    }
    selectedFile = file;
    const reader = new FileReader();
    reader.onload = (e) => {
        elements.previewImage.src = e.target.result;
        elements.uploadArea.style.display = 'none';
        elements.imageContainer.style.display = 'block';
        elements.analyzeSection.style.display = 'block';
        elements.resultsSection.innerHTML = '';
        elements.boundingBoxes.innerHTML = '';
    };
    reader.readAsDataURL(file);
}


async function analyzeImage() {
    if (!selectedFile) return;

    elements.loading.style.display = 'block';
    elements.analyzeBtn.disabled = true;
    elements.resultsSection.innerHTML = '';

    const formData = new FormData();
    formData.append('file', selectedFile);

    try {
        const response = await fetch('/analyze', {
            method: 'POST',
            body: formData
        });

        if (!response.ok) throw new Error('Analysis failed');

        const data = await response.json();
        displayResults(data);

        // Notify chat about new analysis
        addChatMessage('merchant', "Analysis complete. Check the results.");

    } catch (error) {
        console.error('Error:', error);
        addChatMessage('merchant', "System error. Analysis failed.");
    } finally {
        elements.loading.style.display = 'none';
        elements.analyzeBtn.disabled = false;
    }
}


function displayResults(data) {
    // Clear previous bounding boxes
    elements.boundingBoxes.innerHTML = '';

    if (!data.segments || data.segments.length === 0) {
        elements.resultsSection.innerHTML = '<div class="cyber-card">No clothing detected</div>';
        return;
    }


    if (data.style_rating) {
        displayStyleRating(data.style_rating);
    }


    renderBoundingBoxes(data.segments);


    data.segments.forEach((segment, index) => {
        const card = document.createElement('div');
        card.className = 'cyber-card';
        card.style.marginBottom = '20px';
        card.id = `segment-card-${index}`;

        const matchesHtml = segment.matches.map(match => {
            const productJson = JSON.stringify(match.product).replace(/'/g, "\\'").replace(/"/g, '&quot;');
            return `
            <div class="product-card" onclick='equipItem(${productJson}, "${segment.segment.label}")'>
                <img class="product-image" src="${match.product.image_url || '/static/placeholder.png'}" onerror="this.src='/static/placeholder.png'">
                <div class="product-title">${match.product.title}</div>
                <div class="product-price">$${(match.product.price / 100).toFixed(2)}</div>
                <div style="font-size: 0.7rem; color: var(--neon-green); margin-top: 4px;">Match: ${(match.similarity_score * 100).toFixed(0)}%</div>
            </div>
        `}).join('');

        card.innerHTML = `
            <div class="segment-header">
                <img src="data:image/jpeg;base64,${segment.segment.cropped_image_base64}">
                <div>
                    <h3>${segment.segment.label}</h3>
                    <p>${segment.matches.length} matches</p>
                </div>
            </div>
            <div class="results-grid">
                ${matchesHtml}
            </div>
        `;
        elements.resultsSection.appendChild(card);
    });
}


function displayStyleRating(styleRating) {
    const overlay = elements.swagOverlay;
    const ringFill = elements.swagRingFill;
    const scoreNumber = elements.swagScoreNumber;
    const comment = elements.swagComment;

    if (!overlay || !ringFill) return;


    const displayScore = styleRating.score + (Math.random() * 0.9).toFixed(1) * 1;
    const finalScore = Math.min(99.9, displayScore).toFixed(1);


    overlay.style.display = 'flex';


    const circumference = 2 * Math.PI * 45; // radius = 45
    const offset = circumference - (styleRating.score / 100) * circumference;


    ringFill.style.strokeDashoffset = offset;


    scoreNumber.textContent = finalScore;


    comment.textContent = `"${styleRating.comment}"`;

    const scoreEmoji = styleRating.score >= 80 ? '🔥' : styleRating.score >= 50 ? '👀' : '';
    addChatMessage('merchant', `<span style="color: var(--neon-purple);">${scoreEmoji} Style Score: ${finalScore}/100</span><br><em>"${styleRating.comment}"</em>`);
}


function renderBoundingBoxes(segments) {
    const img = elements.previewImage;
    const container = elements.imageContainer;


    if (!img.complete) {
        img.onload = () => renderBoundingBoxes(segments);
        return;
    }


    const imgRect = img.getBoundingClientRect();
    const containerRect = container.getBoundingClientRect();


    const offsetX = imgRect.left - containerRect.left;
    const offsetY = imgRect.top - containerRect.top;


    const scaleX = imgRect.width / img.naturalWidth;
    const scaleY = imgRect.height / img.naturalHeight;

    segments.forEach((segment, index) => {
        const box = segment.segment.bounding_box; // [y0, x0, y1, x1]
        const label = segment.segment.label;


        const y0 = box[0] * scaleY + offsetY;
        const x0 = box[1] * scaleX + offsetX;
        const y1 = box[2] * scaleY + offsetY;
        const x1 = box[3] * scaleX + offsetX;

        const boxEl = document.createElement('div');
        boxEl.className = 'bounding-box';
        boxEl.style.left = `${x0}px`;
        boxEl.style.top = `${y0}px`;
        boxEl.style.width = `${x1 - x0}px`;
        boxEl.style.height = `${y1 - y0}px`;
        boxEl.dataset.index = index;


        const labelEl = document.createElement('div');
        labelEl.className = 'bounding-box-label';
        labelEl.textContent = label;
        boxEl.appendChild(labelEl);


        boxEl.addEventListener('click', () => {
            const card = document.getElementById(`segment-card-${index}`);
            if (card) {
                card.scrollIntoView({ behavior: 'smooth', block: 'start' });
                card.style.borderColor = 'var(--neon-orange)';
                setTimeout(() => {
                    card.style.borderColor = '';
                }, 2000);
            }
        });

        elements.boundingBoxes.appendChild(boxEl);
    });
}


function equipItem(product, label) {

    let slotId = 'acc';
    const l = label.toLowerCase();


    if (l.includes('shirt') || l.includes('jacket') || l.includes('top') || l.includes('dress') || l.includes('hoodie') || l.includes('sweater') || l.includes('blazer') || l.includes('coat')) {
        slotId = 'torso';
    } else if (l.includes('pant') || l.includes('jean') || l.includes('skirt') || l.includes('trouser') || l.includes('shorts')) {
        slotId = 'legs';
    } else if (l.includes('shoe') || l.includes('boot') || l.includes('sneaker') || l.includes('sandal') || l.includes('loafer')) {
        slotId = 'feet';
    } else if (l.includes('hat') || l.includes('cap') || l.includes('beanie') || l.includes('fedora')) {
        slotId = 'head';
    }

    else if (l.includes('watch') || l.includes('wristwatch') || l.includes('smartwatch')) {
        slotId = 'watch';
    } else if (l.includes('belt')) {
        slotId = 'belt';
    } else if (l.includes('bag') || l.includes('backpack') || l.includes('purse') || l.includes('tote') || l.includes('messenger')) {
        slotId = 'bag';
    }


    const slot = document.getElementById(`slot-${slotId}`);
    if (slot) {
        slot.innerHTML = `<img src="${product.image_url}" style="width: 100%; height: 100%; object-fit: cover;">`;
        slot.classList.add('equipped');
    }


    addToCart(product);


    const price = (product.price / 100).toFixed(2);
    sendHiddenMessage(`I'm interested in the ${product.title}. Tell me about it.

--- INVENTORY (ONLY recommend from this list) ---
- Title: ${product.title} | SKU: ${product.sku} | Price: $${price} | ${product.description}
--- END INVENTORY ---`);
}


function addToCart(product) {

    const existingItem = state.cart.find(item => item.sku === product.sku);
    if (existingItem) {
        existingItem.quantity += 1;
    } else {
        state.cart.push({
            ...product,
            quantity: 1
        });
    }
    updateCartUI();
    addChatMessage('merchant', `<span style="color: var(--neon-green);">Added ${product.title} to cart.</span>`);
}

function removeFromCart(sku) {
    const index = state.cart.findIndex(item => item.sku === sku);
    if (index > -1) {
        const item = state.cart[index];
        if (item.quantity > 1) {
            item.quantity -= 1;
        } else {
            state.cart.splice(index, 1);
        }
        updateCartUI();
    }
}

function clearCart() {
    state.cart = [];
    updateCartUI();
}

function updateCartUI() {

}

function checkoutCart() {
    if (state.cart.length === 0) {
        addChatMessage('merchant', '<span style="color: var(--neon-orange)">Cart is empty.</span>');
        return;
    }
    initiateCartCheckout();
}

async function initiateCartCheckout() {
    addChatMessage('merchant', `<em>Initiating checkout...</em>`);

    try {

        const items = state.cart.map(item => ({
            sku: item.sku,
            quantity: item.quantity
        }));

        const response = await fetch('/acp/checkout', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ items })
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || 'Checkout failed');
        }

        const data = await response.json();
        const checkout = data.checkout;


        const itemsHtml = checkout.line_items.map(item => `
            <div class="checkout-item" style="display: flex; gap: 10px; margin-bottom: 8px;">
                ${item.image_url ? `<img src="${item.image_url}" style="width: 40px; height: 40px; object-fit: cover; border: 1px solid var(--neon-blue);">` : ''}
                <div style="flex: 1;">
                    <div style="font-size: 0.8rem;">${item.name}${item.quantity > 1 ? ` x${item.quantity}` : ''}</div>
                    <div style="font-size: 0.7rem; color: var(--neon-orange);">$${(item.total_amount / 100).toFixed(2)}</div>
                </div>
            </div>
        `).join('');

        const checkoutHtml = `
            <div class="cyber-card checkout-card" style="margin-top: 10px; border-color: var(--neon-green);">
                <h4 style="color: var(--neon-green); margin-bottom: 10px;">Transaction Pending</h4>
                ${itemsHtml}
                <div style="font-size: 0.75rem; border-top: 1px solid var(--glass-border); padding-top: 8px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between;">
                        <span>Subtotal:</span>
                        <span>$${(checkout.subtotal / 100).toFixed(2)}</span>
                    </div>
                    <div style="display: flex; justify-content: space-between;">
                        <span>Shipping:</span>
                        <span>$${(checkout.shipping_amount / 100).toFixed(2)}</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; font-weight: bold; color: var(--neon-green);">
                        <span>TOTAL:</span>
                        <span>$${(checkout.total / 100).toFixed(2)}</span>
                    </div>
                </div>
                <div style="font-size: 0.65rem; color: var(--text-muted); margin-bottom: 8px;">
                    TX ID: ${checkout.id.substring(0, 8)}... | ${checkout.line_items.length} item(s)
                </div>
                <button class="btn btn-primary" style="width: 100%; font-size: 0.8rem; padding: 8px;" onclick="completeCheckout('${checkout.id}')">
                    Confirm Payment
                </button>
                <button class="btn" style="width: 100%; font-size: 0.7rem; padding: 5px; margin-top: 5px;" onclick="cancelCheckout('${checkout.id}')">
                    Cancel
                </button>
            </div>
        `;

        addChatMessage('merchant', checkoutHtml);

    } catch (error) {
        console.error('ACP Error:', error);
        addChatMessage('merchant', `<span style="color: var(--neon-orange)">Error: ${error.message}. Please retry.</span>`);
    }
}


function addChatMessage(sender, text) {
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender}`;


    if (sender === 'merchant' && text.includes('[[BUY:')) {
        const match = text.match(/\[\[BUY:\s*(.*?)\]\]/);
        if (match) {
            const sku = match[1];
            text = text.replace(match[0], '');
            initiateCheckout(sku);
        }
    }


    const formattedText = text.replace(/\[\[(.*?)\]\]/g, (match, p1) => {
        return `<span class="chat-link" onmouseover="showTooltip(event, '${p1.replace(/'/g, "\\'")}')" onmouseout="hideTooltip()" onclick="inspectProduct('${p1.replace(/'/g, "\\'")}')">${p1}</span>`;
    });

    msgDiv.innerHTML = formattedText;
    elements.chatMessages.appendChild(msgDiv);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;


    if (sender === 'merchant') {
        msgDiv.style.animation = 'glitch 0.3s ease';
    }
}


async function initiateCheckout(sku) {
    addChatMessage('merchant', `<em>Initiating checkout...</em>`);

    try {
        const response = await fetch('/acp/checkout', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                items: [{ sku: sku.trim(), quantity: 1 }]
            })
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || 'Checkout failed');
        }

        const data = await response.json();
        const checkout = data.checkout;
        const item = checkout.line_items[0];


        const checkoutHtml = `
            <div class="cyber-card checkout-card" style="margin-top: 10px; border-color: var(--neon-green);">
                <h4 style="color: var(--neon-green); margin-bottom: 10px;">Transaction Pending</h4>
                <div class="checkout-item" style="display: flex; gap: 10px; margin-bottom: 10px;">
                    ${item.image_url ? `<img src="${item.image_url}" style="width: 60px; height: 60px; object-fit: cover; border: 1px solid var(--neon-blue);">` : ''}
                    <div style="flex: 1;">
                        <div style="font-weight: bold; font-size: 0.85rem;">${item.name}</div>
                        <div style="font-size: 0.75rem; color: var(--text-muted);">SKU: ${item.sku}</div>
                        <div style="font-size: 0.8rem; color: var(--neon-orange);">$${(item.unit_amount / 100).toFixed(2)}</div>
                    </div>
                </div>
                <div style="font-size: 0.75rem; border-top: 1px solid var(--glass-border); padding-top: 8px; margin-bottom: 8px;">
                    <div style="display: flex; justify-content: space-between;">
                        <span>Subtotal:</span>
                        <span>$${(checkout.subtotal / 100).toFixed(2)}</span>
                    </div>
                    <div style="display: flex; justify-content: space-between;">
                        <span>Shipping:</span>
                        <span>$${(checkout.shipping_amount / 100).toFixed(2)}</span>
                    </div>
                    <div style="display: flex; justify-content: space-between; font-weight: bold; color: var(--neon-green);">
                        <span>TOTAL:</span>
                        <span>$${(checkout.total / 100).toFixed(2)}</span>
                    </div>
                </div>
                <div style="font-size: 0.65rem; color: var(--text-muted); margin-bottom: 8px;">
                    TX ID: ${checkout.id.substring(0, 8)}...
                </div>
                <button class="btn btn-primary" style="width: 100%; font-size: 0.8rem; padding: 8px;" onclick="completeCheckout('${checkout.id}')">
                    Confirm Payment
                </button>
                <button class="btn" style="width: 100%; font-size: 0.7rem; padding: 5px; margin-top: 5px;" onclick="cancelCheckout('${checkout.id}')">
                    Cancel
                </button>
            </div>
        `;

        addChatMessage('merchant', checkoutHtml);

    } catch (error) {
        console.error('ACP Error:', error);
        addChatMessage('merchant', `<span style="color: var(--neon-orange)">Error: ${error.message}. Please retry.</span>`);
    }
}

async function completeCheckout(checkoutId) {
    addChatMessage('merchant', `<em>Initiating payment...</em>`);

    try {

        const response = await fetch(`/acp/checkout/${checkoutId}/stripe-redirect`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });

        if (!response.ok) {
            const errorData = await response.json().catch(() => ({}));
            throw new Error(errorData.detail || 'Failed to create payment session');
        }

        const data = await response.json();


        if (data.checkout_url) {
            addChatMessage('merchant', `<span style="color: var(--neon-green);">Opening payment portal...</span>`);
            // Clear cart
            clearCart();
            window.open(data.checkout_url, '_blank');
        } else {
            throw new Error('No checkout URL returned');
        }

    } catch (error) {
        console.error('Payment Error:', error);
        addChatMessage('merchant', `<span style="color: var(--neon-orange)">Payment Error: ${error.message}. Try again later.</span>`);
    }
}

async function cancelCheckout(checkoutId) {
    try {
        const response = await fetch(`/acp/checkout/${checkoutId}/cancel`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: 'User cancelled' })
        });

        if (!response.ok) throw new Error('Cancel failed');

        addChatMessage('merchant', `<span style="color: var(--text-muted)">Transaction cancelled.</span>`);

    } catch (error) {
        console.error('Cancel Error:', error);
        addChatMessage('merchant', `<span style="color: var(--neon-orange)">Error: Could not cancel. Try again.</span>`);
    }
}


const tooltip = document.getElementById('product-tooltip');
const tooltipTitle = document.getElementById('tooltip-title');
const tooltipInfo = document.getElementById('tooltip-info');

window.showTooltip = function (e, productName) {
    tooltip.style.display = 'block';
    tooltip.style.left = e.pageX + 10 + 'px';
    tooltip.style.top = e.pageY + 10 + 'px';
    tooltipTitle.textContent = productName;
    tooltipInfo.textContent = "Click to ask for details.";
};

window.hideTooltip = function () {
    tooltip.style.display = 'none';
};

async function sendChatMessage() {
    const text = elements.chatInput.value.trim();
    if (!text) return;

    addChatMessage('user', text);
    elements.chatInput.value = '';

    await sendMessageToBackend(text);
}

async function sendHiddenMessage(text) {
    // Don't show user message in chat, but send to backend
    await sendMessageToBackend(text);
}

async function sendMessageToBackend(text) {
    // Add to history
    state.chatHistory.push({ role: "user", content: text });

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: text,
                history: state.chatHistory,
                cart: state.cart
            })
        });

        if (!response.ok) throw new Error('Chat failed');

        const data = await response.json();
        const reply = data.response;

        addChatMessage('merchant', reply);
        state.chatHistory.push({ role: "model", content: reply });

    } catch (error) {
        console.error('Chat Error:', error);
        addChatMessage('merchant', "Connection error.");
    }
}

function inspectProduct(productName) {
    sendHiddenMessage(`Tell me more about the [[${productName}]]. Is it in stock?`);
}
