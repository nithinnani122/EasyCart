// Global Variables
let cartCount = 0;
let currentPage = 1;

// Document Ready Function
$(document).ready(function() {
    // Initialize tooltips
    $('[data-bs-toggle="tooltip"]').tooltip();
    
    // Auto-hide alerts after 5 seconds
    setTimeout(() => {
        $('.alert').fadeOut('slow', function() {
            $(this).remove();
        });
    }, 5000);
    
    // Initialize cart count
    updateCartCount();
    
    // Add to cart button handlers
    $('.add-to-cart-btn').click(function(e) {
        e.preventDefault();
        let button = $(this);
        let productId = button.data('product-id');
        
        animateAddToCart(button);
        addToCart(productId);
    });
    
    // Quantity buttons in cart
    $('.quantity-minus').click(function() {
        let input = $(this).siblings('.quantity-input');
        let currentVal = parseInt(input.val());
        if (currentVal > 1) {
            input.val(currentVal - 1);
            input.trigger('change');
        }
    });
    
    $('.quantity-plus').click(function() {
        let input = $(this).siblings('.quantity-input');
        let currentVal = parseInt(input.val());
        input.val(currentVal + 1);
        input.trigger('change');
    });
    
    $('.quantity-input').change(function() {
        let productId = $(this).data('product-id');
        let quantity = $(this).val();
        updateCartQuantity(productId, quantity);
    });
    
    // Search with debounce
    let searchTimeout;
    $('#search-input').on('input', function() {
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            searchProducts($(this).val());
        }, 500);
    });
    
    // Price filter
    $('#filter-price').click(function() {
        let minPrice = $('#min-price').val();
        let maxPrice = $('#max-price').val();
        filterByPrice(minPrice, maxPrice);
    });
    
    // Category filter
    $('.category-filter').click(function(e) {
        e.preventDefault();
        let category = $(this).data('category');
        filterByCategory(category);
    });
    
    // Smooth scroll to top
    $('#scroll-top').click(function() {
        $('html, body').animate({ scrollTop: 0 }, 'smooth');
    });
    
    // Show/hide scroll top button
    $(window).scroll(function() {
        if ($(this).scrollTop() > 300) {
            $('#scroll-top').fadeIn();
        } else {
            $('#scroll-top').fadeOut();
        }
    });
});

// Cart Functions
function addToCart(productId) {
    $.ajax({
        url: `/add-to-cart/${productId}`,
        method: 'GET',
        success: function(response) {
            updateCartCount();
            showToast('Product added to cart!', 'success');
        },
        error: function() {
            showToast('Error adding to cart!', 'danger');
        }
    });
}

function updateCartQuantity(productId, quantity) {
    $.ajax({
        url: '/update-cart',
        method: 'POST',
        data: {
            product_id: productId,
            quantity: quantity
        },
        success: function(response) {
            updateCartCount();
            updateCartTotal();
            showToast('Cart updated!', 'success');
        },
        error: function() {
            showToast('Error updating cart!', 'danger');
        }
    });
}

function removeFromCart(productId) {
    if (confirm('Are you sure you want to remove this item?')) {
        $.ajax({
            url: `/remove-from-cart/${productId}`,
            method: 'GET',
            success: function(response) {
                location.reload();
            },
            error: function() {
                showToast('Error removing item!', 'danger');
            }
        });
    }
}

function updateCartCount() {
    $.ajax({
        url: '/get-cart-count',
        method: 'GET',
        success: function(data) {
            cartCount = data.count;
            $('.cart-count').text(cartCount);
            if (cartCount > 0) {
                $('.cart-count').show();
            } else {
                $('.cart-count').hide();
            }
        }
    });
}

function updateCartTotal() {
    let total = 0;
    $('.cart-item-price').each(function() {
        total += parseFloat($(this).data('price')) * 
                 parseInt($(this).closest('.cart-item').find('.quantity-input').val());
    });
    $('#cart-total').text('₹' + total.toFixed(2));
    $('#cart-subtotal').text('₹' + total.toFixed(2));
}

// Animation Functions
function animateAddToCart(button) {
    let originalText = button.html();
    button.html('<i class="fas fa-spinner fa-spin"></i> Adding...');
    button.prop('disabled', true);
    
    setTimeout(function() {
        button.html('<i class="fas fa-check"></i> Added!');
        button.addClass('btn-success');
        
        setTimeout(function() {
            button.html(originalText);
            button.removeClass('btn-success');
            button.prop('disabled', false);
        }, 2000);
    }, 500);
}

// Search and Filter Functions
function searchProducts(query) {
    if (query.length >= 2 || query.length === 0) {
        window.location.href = `/user/products?search=${encodeURIComponent(query)}`;
    }
}

function filterByCategory(category) {
    window.location.href = `/user/products?category=${encodeURIComponent(category)}`;
}

function filterByPrice(minPrice, maxPrice) {
    if (minPrice && maxPrice) {
        window.location.href = `/user/products?min_price=${minPrice}&max_price=${maxPrice}`;
    }
}

function clearFilters() {
    window.location.href = '/user/products';
}

// Toast Notification
function showToast(message, type = 'success') {
    let toastHtml = `
        <div class="position-fixed bottom-0 end-0 p-3" style="z-index: 11">
            <div class="toast align-items-center text-white bg-${type} border-0" role="alert">
                <div class="d-flex">
                    <div class="toast-body">
                        <i class="fas fa-${type === 'success' ? 'check-circle' : 'exclamation-circle'} me-2"></i>
                        ${message}
                    </div>
                    <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button>
                </div>
            </div>
        </div>
    `;
    
    $('body').append(toastHtml);
    let toast = new bootstrap.Toast($('.toast').last());
    toast.show();
    
    setTimeout(() => {
        $('.toast').last().remove();
    }, 3000);
}

// Loading Spinner
function showLoading() {
    let spinner = `
        <div class="spinner-overlay">
            <div class="text-center">
                <div class="spinner-border text-light" style="width: 3rem; height: 3rem;" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
                <p class="text-white mt-2">Processing...</p>
            </div>
        </div>
    `;
    $('body').append(spinner);
}

function hideLoading() {
    $('.spinner-overlay').remove();
}

// Form Validation
function validateForm(formId) {
    let form = document.getElementById(formId);
    let inputs = form.querySelectorAll('input[required], select[required], textarea[required]');
    let isValid = true;
    
    inputs.forEach(input => {
        if (!input.value.trim()) {
            input.classList.add('is-invalid');
            isValid = false;
        } else {
            input.classList.remove('is-invalid');
        }
    });
    
    return isValid;
}

// Password Strength Checker
function checkPasswordStrength(password) {
    let strength = 0;
    
    if (password.length >= 6) strength++;
    if (password.match(/[a-z]+/)) strength++;
    if (password.match(/[A-Z]+/)) strength++;
    if (password.match(/[0-9]+/)) strength++;
    if (password.match(/[$@#&!]+/)) strength++;
    
    let strengthText = '';
    let strengthColor = '';
    let strengthWidth = '';
    
    switch(strength) {
        case 0:
        case 1:
            strengthText = 'Weak';
            strengthColor = 'danger';
            strengthWidth = '25%';
            break;
        case 2:
        case 3:
            strengthText = 'Medium';
            strengthColor = 'warning';
            strengthWidth = '50%';
            break;
        case 4:
        case 5:
            strengthText = 'Strong';
            strengthColor = 'success';
            strengthWidth = '100%';
            break;
    }
    
    return { text: strengthText, color: strengthColor, width: strengthWidth };
}

// Update password strength indicator
$('#password').on('input', function() {
    let password = $(this).val();
    let strength = checkPasswordStrength(password);
    
    if (password.length > 0) {
        let indicator = `
            <div class="progress mt-2" style="height: 5px;">
                <div class="progress-bar bg-${strength.color}" style="width: ${strength.width}"></div>
            </div>
            <small class="text-${strength.color}">Password Strength: ${strength.text}</small>
        `;
        
        if ($('#password-strength').length === 0) {
            $(this).after(`<div id="password-strength">${indicator}</div>`);
        } else {
            $('#password-strength').html(indicator);
        }
    } else {
        $('#password-strength').remove();
    }
});

// Payment Success Handler
function handlePaymentSuccess(response) {
    showLoading();
    
    $.ajax({
        url: '/payment-success',
        method: 'POST',
        contentType: 'application/json',
        data: JSON.stringify({
            razorpay_payment_id: response.razorpay_payment_id,
            razorpay_order_id: response.razorpay_order_id,
            razorpay_signature: response.razorpay_signature
        }),
        success: function(data) {
            hideLoading();
            if (data.success) {
                showToast('Payment successful! Order placed.', 'success');
                setTimeout(() => {
                    window.location.href = `/user/order/${data.order_number}`;
                }, 2000);
            } else {
                showToast('Payment verification failed!', 'danger');
            }
        },
        error: function() {
            hideLoading();
            showToast('An error occurred!', 'danger');
        }
    });
}

// Image Preview
function previewImage(input, previewId) {
    if (input.files && input.files[0]) {
        let reader = new FileReader();
        
        reader.onload = function(e) {
            $(`#${previewId}`).attr('src', e.target.result).show();
        };
        
        reader.readAsDataURL(input.files[0]);
    }
}

// Quantity Input Validation
$('input[type="number"]').on('keypress', function(e) {
    if (e.which === 45 || e.which === 46) {
        e.preventDefault();
    }
});

// Phone Number Validation
$('#phone').on('input', function() {
    $(this).val($(this).val().replace(/[^0-9]/g, '').slice(0, 10));
});

// PIN Code Validation
$('#pincode').on('input', function() {
    $(this).val($(this).val().replace(/[^0-9]/g, '').slice(0, 6));
});

// Email Validation
function validateEmail(email) {
    let re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

// Scroll to Top Function
function scrollToTop() {
    $('html, body').animate({ scrollTop: 0 }, 'smooth');
}

// Print Invoice
function printInvoice() {
    window.print();
}

// Download Invoice as PDF
function downloadInvoice() {
    window.print();
    // In production, you can implement PDF generation here
}

// Confirmation Dialog
function confirmAction(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// Lazy Load Images
document.addEventListener("DOMContentLoaded", function() {
    let lazyImages = [].slice.call(document.querySelectorAll("img.lazy"));
    
    if ("IntersectionObserver" in window) {
        let lazyImageObserver = new IntersectionObserver(function(entries, observer) {
            entries.forEach(function(entry) {
                if (entry.isIntersecting) {
                    let lazyImage = entry.target;
                    lazyImage.src = lazyImage.dataset.src;
                    lazyImage.classList.remove("lazy");
                    lazyImageObserver.unobserve(lazyImage);
                }
            });
        });
        
        lazyImages.forEach(function(lazyImage) {
            lazyImageObserver.observe(lazyImage);
        });
    }
});

// Add to Compare (Optional Feature)
let compareList = [];

function addToCompare(productId, productName) {
    if (compareList.length >= 4) {
        showToast('You can compare up to 4 products only!', 'warning');
        return;
    }
    
    if (!compareList.includes(productId)) {
        compareList.push(productId);
        showToast(`${productName} added to compare!`, 'success');
        updateCompareBadge();
    } else {
        showToast('Product already in compare list!', 'info');
    }
}

function updateCompareBadge() {
    $('#compare-count').text(compareList.length);
    if (compareList.length > 0) {
        $('#compare-count').show();
    } else {
        $('#compare-count').hide();
    }
}

// Wishlist Functions (Optional Feature)
let wishlist = JSON.parse(localStorage.getItem('wishlist') || '[]');

function addToWishlist(productId, productName) {
    if (!wishlist.includes(productId)) {
        wishlist.push(productId);
        localStorage.setItem('wishlist', JSON.stringify(wishlist));
        showToast(`${productName} added to wishlist!`, 'success');
        updateWishlistBadge();
    } else {
        showToast('Product already in wishlist!', 'info');
    }
}

function removeFromWishlist(productId) {
    wishlist = wishlist.filter(id => id != productId);
    localStorage.setItem('wishlist', JSON.stringify(wishlist));
    updateWishlistBadge();
    location.reload();
}

function updateWishlistBadge() {
    $('#wishlist-count').text(wishlist.length);
    if (wishlist.length > 0) {
        $('#wishlist-count').show();
    } else {
        $('#wishlist-count').hide();
    }
}

// Initialize wishlist badge on load
$(document).ready(function() {
    updateWishlistBadge();
});

// Export Functions for Global Use
window.addToCart = addToCart;
window.updateCartQuantity = updateCartQuantity;
window.removeFromCart = removeFromCart;
window.showToast = showToast;
window.showLoading = showLoading;
window.hideLoading = hideLoading;
window.validateForm = validateForm;
window.handlePaymentSuccess = handlePaymentSuccess;
window.previewImage = previewImage;
window.scrollToTop = scrollToTop;
window.printInvoice = printInvoice;
window.downloadInvoice = downloadInvoice;
window.addToWishlist = addToWishlist;
window.removeFromWishlist = removeFromWishlist;
window.addToCompare = addToCompare;
window.filterByCategory = filterByCategory;
window.clearFilters = clearFilters;