"""Fixed vocabularies shared by the database, the API contract and the rules.

Each is a `Literal` type for code and a tuple of its values for CHECK
constraints and validation.
"""

from typing import Final, Literal, get_args

AccountStatus = Literal["pending_verification", "active", "suspended", "closed"]
StaffRole = Literal["member", "moderator", "administrator", "super_administrator"]
Locale = Literal["en", "fr"]
Visibility = Literal["private", "group", "members"]
"""Who may see a profile field: only the owner, the owner's board, or every verified member."""
PrivacyField = Literal["phone", "whatsapp", "email", "country", "directory"]
SeatStatus = Literal["open", "pending", "confirmed", "declined"]
GroupStatus = Literal["draft", "active", "archived", "completed"]
UpgradeOfferStatus = Literal["pending", "accepted", "declined", "expired"]
GiftStatus = Literal["pending", "confirmed", "disputed", "resolved"]
ReviewStatus = Literal["pending", "confirmed", "declined"]
ProposalAction = Literal["assign", "vacate"]
ProposalStatus = Literal["pending", "applied", "rejected", "cancelled"]
TokenPurpose = Literal["email_verification", "password_reset"]
MessageModeration = Literal["visible", "hidden", "deleted"]
ReportTarget = Literal["message", "user"]
ReportCategory = Literal["spam", "harassment", "inappropriate", "privacy", "other"]
ReportStatus = Literal["open", "actioned", "dismissed"]
ModerationActionType = Literal[
    "warn", "restrict_chat", "suspend", "reactivate", "hide_message", "restore_message"
]
EmailStatus = Literal["queued", "sent", "failed"]
SupportCategory = Literal["account", "technical", "privacy", "other"]
SupportStatus = Literal["open", "in_progress", "resolved"]
ClosureStatus = Literal["pending", "completed", "rejected"]

ACCOUNT_STATUSES: Final = get_args(AccountStatus)
STAFF_ROLES: Final = get_args(StaffRole)
LOCALES: Final = get_args(Locale)
VISIBILITIES: Final = get_args(Visibility)
PRIVACY_FIELDS: Final = get_args(PrivacyField)
SEAT_STATUSES: Final = get_args(SeatStatus)
GROUP_STATUSES: Final = get_args(GroupStatus)
UPGRADE_OFFER_STATUSES: Final = get_args(UpgradeOfferStatus)
GIFT_STATUSES: Final = get_args(GiftStatus)
REVIEW_STATUSES: Final = get_args(ReviewStatus)
PROPOSAL_ACTIONS: Final = get_args(ProposalAction)
PROPOSAL_STATUSES: Final = get_args(ProposalStatus)
TOKEN_PURPOSES: Final = get_args(TokenPurpose)
MESSAGE_MODERATION: Final = get_args(MessageModeration)
REPORT_TARGETS: Final = get_args(ReportTarget)
REPORT_CATEGORIES: Final = get_args(ReportCategory)
REPORT_STATUSES: Final = get_args(ReportStatus)
MODERATION_ACTIONS: Final = get_args(ModerationActionType)
EMAIL_STATUSES: Final = get_args(EmailStatus)
SUPPORT_CATEGORIES: Final = get_args(SupportCategory)
SUPPORT_STATUSES: Final = get_args(SupportStatus)
CLOSURE_STATUSES: Final = get_args(ClosureStatus)

LEVELS: Final = ("GENESIS", "IGNITE", "ASCEND", "SUMMIT", "APEX")
REVIEW_TYPES: Final = (
    ("member_welcomed", "Member welcomed", "The member has been welcomed to the board."),
    ("profile_reviewed", "Profile reviewed", "The member's profile has been reviewed."),
)
