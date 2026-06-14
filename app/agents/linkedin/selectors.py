"""LinkedIn page CSS selectors."""

LOGIN_USERNAME = "#username"
LOGIN_PASSWORD = "#password"
LOGIN_SUBMIT = 'button[type="submit"]'

JOB_SEARCH_BOX = "#jobs-search-box-keyword-id-ember*"
JOB_SEARCH_LOCATION = "#jobs-search-box-location-id-ember*"
JOB_SEARCH_SUBMIT = "button[aria-label='Search']"
JOB_CARDS = ".jobs-search-results__list-item"
JOB_TITLE = ".job-card-list__title"
JOB_COMPANY = ".job-card-container__company-name"
JOB_LOCATION = ".job-card-container__metadata-item"
JOB_LINK = "a.job-card-list__title"

EASY_APPLY_BUTTON = "button[aria-label*='Easy Apply']"
APPLY_NEXT_BUTTON = "button[aria-label='Continue to next step']"
APPLY_REVIEW_BUTTON = "button[aria-label='Review your application']"
APPLY_SUBMIT_BUTTON = "button[aria-label='Submit application']"
APPLY_DONE_BUTTON = "button[aria-label='Dismiss']"
APPLY_PHONE = "input[id*='phoneNumber']"
APPLY_RESUME_UPLOAD = "input[name='file']"
APPLY_FOLLOW_CHECKBOX = "label[for='follow-company-checkbox']"