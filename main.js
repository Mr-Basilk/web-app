// Cart Management
let cart = []

// Initialize cart from localStorage
function initializeCart() {
  const savedCart = localStorage.getItem("restaurant_cart")
  if (savedCart) {
    try {
      cart = JSON.parse(savedCart)
    } catch (e) {
      console.error("Error parsing cart data:", e)
      cart = []
    }
  }
  updateCartCount()
}

// Save cart to localStorage
function saveCart(cartData) {
  cart = cartData
  localStorage.setItem("restaurant_cart", JSON.stringify(cart))
  updateCartCount()
}

// Get cart data
function getCart() {
  return cart
}

// Add item to cart
function addToCart(item) {
  const existingItem = cart.find((cartItem) => cartItem.id === item.id)

  if (existingItem) {
    existingItem.quantity += item.quantity || 1
  } else {
    cart.push({
      id: item.id,
      name: item.name,
      price: item.price,
      image: item.image,
      quantity: item.quantity || 1,
    })
  }

  saveCart(cart)
  showToast(`${item.name} added to cart!`, "success")
}

// Remove item from cart
function removeFromCart(itemId) {
  cart = cart.filter((item) => item.id !== itemId)
  saveCart(cart)
  showToast("Item removed from cart", "info")
}

// Update cart count in navigation
function updateCartCount() {
  const cartCount = document.getElementById("cart-count")
  if (cartCount) {
    const totalItems = cart.reduce((sum, item) => sum + item.quantity, 0)
    cartCount.textContent = totalItems

    // Show/hide cart count badge
    if (totalItems > 0) {
      cartCount.style.display = "flex"
    } else {
      cartCount.style.display = "none"
    }
  }
}

// Format price with commas
function formatPrice(price) {
  return new Intl.NumberFormat("en-US").format(price)
}

// Show toast notification
function showToast(message, type = "info") {
  const toast = document.getElementById("toast")
  if (!toast) {
    console.warn("Toast element not found")
    return
  }

  const toastMessage = toast.querySelector(".toast-message")
  const toastIcon = toast.querySelector(".toast-icon")

  if (toastMessage) toastMessage.textContent = message

  // Set icon based on type
  let iconClass = "fas fa-info-circle"
  if (type === "success") iconClass = "fas fa-check-circle"
  else if (type === "error") iconClass = "fas fa-exclamation-circle"
  else if (type === "warning") iconClass = "fas fa-exclamation-triangle"

  if (toastIcon) toastIcon.className = `toast-icon ${iconClass}`
  toast.className = `toast ${type} show`

  // Auto hide after 4 seconds
  setTimeout(() => {
    toast.classList.remove("show")
  }, 4000)
}

// Set loading state for buttons
function setLoadingState(button, isLoading) {
  if (!button) return

  if (isLoading) {
    button.disabled = true
    button.classList.add("loading")
    button.dataset.originalText = button.innerHTML
    button.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Loading...'
  } else {
    button.disabled = false
    button.classList.remove("loading")
    if (button.dataset.originalText) {
      button.innerHTML = button.dataset.originalText
      delete button.dataset.originalText
    }
  }
}

// Initialize when DOM is loaded
document.addEventListener("DOMContentLoaded", () => {
  initializeCart()
  initializeNavigation()
  initializeAddToCartButtons()
  initializeFlashMessages()
})

// Navigation functionality
function initializeNavigation() {
  const navToggle = document.getElementById("nav-toggle")
  const navMenu = document.getElementById("nav-menu")

  if (navToggle && navMenu) {
    navToggle.addEventListener("click", () => {
      navMenu.classList.toggle("active")
    })

    // Close menu when clicking outside
    document.addEventListener("click", (e) => {
      if (!navToggle.contains(e.target) && !navMenu.contains(e.target)) {
        navMenu.classList.remove("active")
      }
    })
  }
}

// Initialize add to cart buttons
function initializeAddToCartButtons() {
  const addToCartButtons = document.querySelectorAll(".add-to-cart-btn")

  addToCartButtons.forEach((button) => {
    button.addEventListener("click", function (e) {
      e.preventDefault()
      e.stopPropagation()

      const itemData = {
        id: Number.parseInt(this.getAttribute("data-id")),
        name: this.getAttribute("data-name"),
        price: Number.parseFloat(this.getAttribute("data-price")),
        image: this.getAttribute("data-image"),
        quantity: 1,
      }

      // Validate data
      if (!itemData.id || !itemData.name || !itemData.price) {
        showToast("Invalid item data", "error")
        return
      }

      addToCart(itemData)
    })
  })
}

// Initialize flash messages
function initializeFlashMessages() {
  const flashMessages = document.querySelectorAll(".flash-message")

  flashMessages.forEach((message) => {
    const closeBtn = message.querySelector(".flash-close")
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        message.remove()
      })
    }

    // Auto remove after 5 seconds
    setTimeout(() => {
      if (message.parentNode) {
        message.remove()
      }
    }, 5000)
  })
}

// Form validation helpers
function validateEmail(email) {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/
  return emailRegex.test(email)
}

function validatePhone(phone) {
  const phoneRegex = /^\+?[\d\s\-()]{10,}$/
  return phoneRegex.test(phone)
}

function validatePassword(password) {
  return password && password.length >= 6
}

// Generic form submission handler
async function submitForm(formElement, url, options = {}) {
  const formData = new FormData(formElement)
  const data = Object.fromEntries(formData.entries())

  try {
    const response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
      body: JSON.stringify(data),
    })

    // Check if response is JSON
    const contentType = response.headers.get("content-type")
    if (contentType && contentType.includes("application/json")) {
      const result = await response.json()
      return result
    } else {
      // Handle non-JSON responses
      const text = await response.text()
      console.error("Non-JSON response:", text)
      return {
        success: false,
        message: "Server returned an unexpected response",
      }
    }
  } catch (error) {
    console.error("Form submission error:", error)
    return {
      success: false,
      message: "Network error. Please check your connection and try again.",
    }
  }
}

// API helper function
async function apiRequest(url, options = {}) {
  try {
    const response = await fetch(url, {
      headers: {
        "Content-Type": "application/json",
        ...options.headers,
      },
      ...options,
    })

    const contentType = response.headers.get("content-type")
    if (contentType && contentType.includes("application/json")) {
      return await response.json()
    } else {
      throw new Error("Server returned non-JSON response")
    }
  } catch (error) {
    console.error("API request error:", error)
    return {
      success: false,
      message: "Network error occurred",
    }
  }
}

// Smooth scrolling for anchor links
document.addEventListener("click", (e) => {
  if (e.target.matches('a[href^="#"]')) {
    e.preventDefault()
    const targetId = e.target.getAttribute("href").substring(1)
    const targetElement = document.getElementById(targetId)

    if (targetElement) {
      targetElement.scrollIntoView({
        behavior: "smooth",
        block: "start",
      })
    }
  }
})

// Lazy loading for images
function initializeLazyLoading() {
  const images = document.querySelectorAll("img[data-src]")

  const imageObserver = new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        const img = entry.target
        img.src = img.dataset.src
        img.removeAttribute("data-src")
        observer.unobserve(img)
      }
    })
  })

  images.forEach((img) => imageObserver.observe(img))
}

// Initialize lazy loading if supported
if ("IntersectionObserver" in window) {
  initializeLazyLoading()
}

// Handle network errors globally
window.addEventListener("online", () => {
  showToast("Connection restored", "success")
})

window.addEventListener("offline", () => {
  showToast("Connection lost. Please check your internet.", "warning")
})

// Export functions for global use
window.addToCart = addToCart
window.removeFromCart = removeFromCart
window.getCart = getCart
window.saveCart = saveCart
window.updateCartCount = updateCartCount
window.formatPrice = formatPrice
window.showToast = showToast
window.setLoadingState = setLoadingState
window.submitForm = submitForm
window.apiRequest = apiRequest
window.validateEmail = validateEmail
window.validatePhone = validatePhone
window.validatePassword = validatePassword
